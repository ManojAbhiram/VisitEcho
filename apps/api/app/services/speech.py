import base64
import io
import os
import shutil
import subprocess
import wave

import httpx

from ..core.domain import FIXTURE_ANSWERS, FIXTURE_TRANSLATIONS, timestamp


MAX_CAPTURE_BYTES = 2 * 1024 * 1024
MAX_AUDIO_BYTES = 12 * 1024 * 1024
MAX_JOB_ATTEMPTS = 3
SUPPORTED_AUDIO = {'audio/webm', 'video/webm', 'audio/ogg', 'audio/wav', 'audio/x-wav', 'audio/mp4', 'video/mp4', 'audio/mpeg'}


class SpeechUnavailable(Exception):
    pass


class SpeechTimeout(SpeechUnavailable):
    pass


class Speech:
    def __init__(
        self,
        mode,
        credential='',
        *,
        wispr_key='',
        wispr_endpoint='',
        provider='',
    ):
        self.mode = mode
        self.credential = credential
        self.wispr_key = wispr_key or os.getenv('WISPR_FLOW_API_KEY', '')
        self.wispr_endpoint = wispr_endpoint or os.getenv('WISPR_FLOW_ENDPOINT', 'https://platform-api.wisprflow.ai/api/v1/dash/api')
        self.provider = provider or os.getenv('VISITECHO_SPEECH_PROVIDER', 'auto')
        if self.provider not in ('auto', 'wispr', 'sarvam'):
            raise ValueError('Invalid VISITECHO_SPEECH_PROVIDER.')
        if mode == 'real' and not (self.wispr_key if self.active_stt_provider == 'wispr' else self.credential):
            raise ValueError('Real speech requires a key for the selected transcription provider.')

    @property
    def active_stt_provider(self):
        if self.mode != 'real':
            return self.mode
        if self.provider == 'wispr' or (self.provider == 'auto' and self.wispr_key):
            return 'wispr'
        if self.credential:
            return 'sarvam'
        return 'none'

    def request(self, path, timeout, **data):
        try:
            response = httpx.post(
                f'https://api.sarvam.ai/{path}', headers={'api-subscription-key': self.credential},
                timeout=timeout, **data,
            )
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException:
            raise SpeechTimeout from None
        except (httpx.HTTPError, ValueError):
            raise SpeechUnavailable from None

    def transcribe_wispr(self, audio, media_type, context):
        """Transcribe audio via Wispr Flow REST API, preserving verbatim text when available."""
        if not self.wispr_key:
            raise SpeechUnavailable
        lang_hint = context.get('language') or 'en'
        payload = {
            'audio': base64.b64encode(audio).decode('ascii'),
            'languages': list(dict.fromkeys((lang_hint, 'en', 'hi', 'te'))),
            'context': {
                'app': {'name': 'VisitEcho', 'type': 'healthcare'},
                'dictionary_context': ['VisitEcho', 'paracetamol', 'tablet', 'follow-up'],
                'verbatim': True,
            },
        }
        try:
            response = httpx.post(
                self.wispr_endpoint,
                headers={
                    'Authorization': f'Bearer {self.wispr_key}',
                    'Content-Type': 'application/json',
                },
                json=payload,
                timeout=4.0,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException:
            raise SpeechTimeout from None
        except (httpx.HTTPError, ValueError):
            raise SpeechUnavailable from None
        if not isinstance(data, dict):
            raise SpeechUnavailable
        raw_text = data.get('raw_text') or data.get('verbatim')
        verbatim = isinstance(raw_text, str) and bool(raw_text.strip())
        transcript = raw_text if verbatim else data.get('text') or data.get('transcript')
        detected = data.get('detected_language') or data.get('language')
        if isinstance(detected, str):
            detected = detected.split('-')[0].lower()
        if not isinstance(transcript, str) or len(transcript) > 2000 or not any(ch.isalnum() for ch in transcript):
            transcript = ''
        return transcript.strip(), detected if detected in ('en', 'hi', 'te') else None, verbatim

    def transcribe(self, audio, media_type, scenario, context):
        text, language, _, _ = self.transcribe_with_source(audio, media_type, scenario, context)
        return text, language

    def transcribe_with_source(self, audio, media_type, scenario, context):
        if self.mode == 'disabled':
            raise SpeechUnavailable
        if self.mode == 'fixture':
            transcript, language = self.fixture_transcript(scenario, context)
            return transcript, language, 'fixture', False
        if self.active_stt_provider == 'wispr':
            try:
                transcript, language, verbatim = self.transcribe_wispr(audio, media_type, context)
                return transcript, language, 'wispr', verbatim
            except SpeechUnavailable:
                if not self.credential or self.provider == 'wispr':
                    raise
        extension = {'audio/ogg': 'ogg', 'audio/wav': 'wav', 'audio/x-wav': 'wav', 'audio/mp4': 'mp4', 'video/mp4': 'mp4', 'audio/mpeg': 'mp3'}.get(media_type, 'webm')
        response = self.request('speech-to-text', 2.5, data={
            'model': 'saaras:v4', 'mode': 'codemix', 'language_code': 'unknown',
        }, files={'file': (f'capture.{extension}', audio, media_type)})
        if not isinstance(response, dict):
            raise SpeechUnavailable
        confidence = response.get('language_probability')
        language = response.get('language_code')
        if not isinstance(confidence, (float, int)) or confidence < 0.75 or not isinstance(language, str):
            language = None
        else:
            language = language.split('-')[0]
        transcript = response.get('transcript')
        if not isinstance(transcript, str) or len(transcript) > 2000 or not any(ch.isalnum() for ch in transcript):
            transcript = ''
        return transcript.strip(), language if language in ('en', 'hi', 'te') else None, 'sarvam', False

    @staticmethod
    def fixture_transcript(scenario, context):
        language = context['language']
        if scenario == 'timeout':
            raise SpeechTimeout
        if scenario in ('unreliable', 'empty'):
            return '', None
        if scenario == 'urgent':
            return {'en': 'I cannot breathe', 'hi': 'सांस लेने में दिक्कत है', 'te': 'ఊపిరి ఆడటం లేదు'}[language], language
        if scenario == 'telugu-english':
            return 'నాకు మూడు రోజులుగా mild cough ఉంది', 'te'
        if scenario == 'hindi-english':
            return 'मुझे तीन दिनों से mild cough है', 'hi'
        if scenario == 'mixed':
            return 'నాకు खांसी है for three days', None
        if context['purpose'] == 'consent':
            words = {'en': ('I agree', 'I decline'), 'hi': ('मैं सहमत हूँ', 'मैं असहमत हूँ'), 'te': ('నేను అంగీకరిస్తున్నాను', 'నేను అంగీకరించను')}
            return words[language][scenario == 'decline'], language
        if context['purpose'] == 'teach-back':
            return context['text'], language
        return FIXTURE_ANSWERS.get(context['prompt'], 'A mild cough'), 'en'

    def synthesize(self, text, language):
        if self.mode == 'disabled':
            raise SpeechUnavailable
        if self.mode == 'fixture':
            data = self.fixture_audio(text, language)
        else:
            response = self.request('text-to-speech', 12, json={
                'text': text, 'language_code': f'{language}-IN', 'model': 'bulbul:v3',
                'speaker': 'shubh', 'output_audio_codec': 'wav',
            })
            try:
                data = base64.b64decode(response['audios'][0], validate=True)
            except (KeyError, IndexError, TypeError, ValueError):
                raise SpeechUnavailable from None
        if len(data) > MAX_AUDIO_BYTES or data[:4] != b'RIFF' or data[8:12] != b'WAVE':
            raise SpeechUnavailable
        return data

    def translate(self, text, language):
        if self.mode == 'fixture':
            return FIXTURE_TRANSLATIONS.get(text)
        if self.mode == 'disabled':
            return None
        model = 'sarvam-translate:v1' if language else 'mayura:v1'
        if not language and len(text) > 1000:
            return None
        try:
            response = self.request('translate', 2.5, json={
                'input': text, 'source_language_code': f'{language}-IN' if language else 'auto',
                'target_language_code': 'en-IN', 'model': model,
            })
        except SpeechUnavailable:
            return None
        result = response.get('translated_text') if isinstance(response, dict) else None
        return result if isinstance(result, str) and 0 < len(result) <= 2500 else None

    @staticmethod
    def fixture_audio(text, language):
        espeak = shutil.which('espeak-ng') or shutil.which('espeak')
        try:
            if espeak:
                result = subprocess.run(
                    [espeak, '-b', '1', '-v', language, '--stdout', '--stdin'],
                    input=text.encode(), capture_output=True, check=True, timeout=12,
                )
                # eSpeak uses placeholder lengths when writing to stdout.
                audio = bytearray(result.stdout)
                if len(audio) < 44 or audio[36:40] != b'data':
                    raise SpeechUnavailable
                audio[4:8] = (len(audio) - 8).to_bytes(4, 'little')
                audio[40:44] = (len(audio) - 44).to_bytes(4, 'little')
                return bytes(audio)
            if os.name == 'nt' and language == 'en':
                command = (
                    '$ErrorActionPreference = "Stop"; Add-Type -AssemblyName System.Speech; '
                    '$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                    '$stream = New-Object System.IO.MemoryStream; '
                    '$voice.SetOutputToWaveStream($stream); '
                    '$voice.Speak([Console]::In.ReadToEnd()); '
                    '[Console]::Write([Convert]::ToBase64String($stream.ToArray())); '
                    '$voice.Dispose(); $stream.Dispose()'
                )
                result = subprocess.run(
                    ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                    input=text.encode(), capture_output=True, check=True, timeout=12,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                return base64.b64decode(result.stdout, validate=True)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise SpeechUnavailable from None
        raise SpeechUnavailable


def valid_audio_header(audio, media_type):
    if media_type in ('audio/webm', 'video/webm'):
        return audio.startswith(b'\x1a\x45\xdf\xa3')
    if media_type == 'audio/ogg':
        return audio.startswith(b'OggS')
    if media_type in ('audio/mp4', 'video/mp4'):
        return audio[4:8] == b'ftyp'
    if media_type == 'audio/mpeg':
        return audio.startswith(b'ID3') or (len(audio) >= 2 and audio[0] == 0xFF and audio[1] & 0xE0 == 0xE0)
    try:
        with wave.open(io.BytesIO(audio)) as stream:
            return 0 < stream.getnframes() < 30 * stream.getframerate()
    except (wave.Error, EOFError, ValueError):
        return False


def process_audio_job(store, speech):
    query = "status='pending' OR (status='preparing' AND lease_until < ?)"
    with store.connect() as db:
        exists = db.execute(f'SELECT 1 FROM audio_jobs WHERE {query} LIMIT 1', (timestamp(),)).fetchone()
    if not exists:
        return
    with store.connect(write=True) as db:
        job = db.execute(f'SELECT * FROM audio_jobs WHERE {query} LIMIT 1', (timestamp(),)).fetchone()
        if not job:
            return
        key = (job['visit_id'], job['version'])
        visit = store.visit(db, job['visit_id'])
        if not visit or not visit['plan'] or visit['plan']['version'] != job['version']:
            db.execute('DELETE FROM audio_jobs WHERE visit_id=? AND version=?', key)
            return
        if job['attempts'] >= MAX_JOB_ATTEMPTS:
            db.execute("UPDATE audio_jobs SET status='failed' WHERE visit_id=? AND version=?", key)
            return
        lease = timestamp(seconds=25)
        db.execute("UPDATE audio_jobs SET status='preparing', lease_until=?, attempts=attempts+1 WHERE visit_id=? AND version=?", (lease, *key))
        words = '\n'.join(item['text'] for item in visit['plan']['items'])
    try:
        audio = speech.synthesize(words, job['language'])
    except SpeechUnavailable:
        audio = None
    with store.connect(write=True) as db:
        db.execute('''
            UPDATE audio_jobs SET status=?, audio=?, lease_until=NULL
            WHERE visit_id=? AND version=? AND lease_until=?
        ''', ('ready' if audio else 'failed', audio, *key, lease))
