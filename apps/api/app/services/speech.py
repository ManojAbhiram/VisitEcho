import asyncio
import base64
import io
import json
import logging
import math
import os
import shutil
import struct
import subprocess
from urllib.parse import quote
import wave

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from ..core.domain import FIXTURE_ANSWERS, FIXTURE_TRANSLATIONS, timestamp


MAX_CAPTURE_BYTES = 2 * 1024 * 1024
MAX_AUDIO_BYTES = 12 * 1024 * 1024
MAX_JOB_ATTEMPTS = 3
AUDIO_FORMATS = {
    'audio/webm': 'matroska', 'video/webm': 'matroska', 'audio/ogg': 'ogg',
    'audio/wav': 'wav', 'audio/x-wav': 'wav', 'audio/mp4': 'mov', 'video/mp4': 'mov', 'audio/mpeg': 'mp3',
}
SUPPORTED_AUDIO = set(AUDIO_FORMATS)
SAMPLE_RATE = 16_000
PCM_BYTES_PER_SECOND = SAMPLE_RATE * 2
PACKET_DURATION = 1
PACKET_BYTES = PCM_BYTES_PER_SECOND * PACKET_DURATION
# The WebSocket debug log can include the handshake query and patient speech frames.
WISPR_SOCKET_LOGGER = logging.Logger('visitecho.wispr', level=logging.CRITICAL + 1)


class SpeechUnavailable(Exception):
    pass


class SpeechTimeout(SpeechUnavailable):
    pass


def audio_decode_command(media_type):
    if media_type not in AUDIO_FORMATS:
        raise SpeechUnavailable
    return [
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin',
        '-protocol_whitelist', 'pipe', '-probesize', '32768', '-analyzeduration', '1',
        '-f', AUDIO_FORMATS[media_type], '-i', 'pipe:0', '-map', '0:a:0',
        '-t', '30', '-ac', '1', '-ar', str(SAMPLE_RATE), '-f', 's16le', 'pipe:1',
    ]


def wispr_wav(audio, media_type):
    if not valid_audio_header(audio, media_type):
        raise SpeechUnavailable
    samples = b''
    if media_type in ('audio/wav', 'audio/x-wav'):
        with wave.open(io.BytesIO(audio)) as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) == (1, 2, SAMPLE_RATE):
                samples = source.readframes(source.getnframes())
                if len(samples) != source.getnframes() * 2:
                    raise SpeechUnavailable
    if not samples:
        try:
            samples = subprocess.run(
                audio_decode_command(media_type), input=audio, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, timeout=3, check=True,
            ).stdout
        except subprocess.TimeoutExpired:
            raise SpeechTimeout from None
        except (OSError, subprocess.SubprocessError):
            raise SpeechUnavailable from None
    if not samples:
        raise SpeechUnavailable
    output = io.BytesIO()
    with wave.open(output, 'wb') as target:
        target.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        target.writeframes(samples)
    return output.getvalue()


def wispr_payload(context):
    return {
        'language': list(dict.fromkeys((context.get('language') or 'en', 'en', 'hi', 'te'))),
        'context': {
            'app': {'name': 'VisitEcho', 'type': 'other'},
            'dictionary_context': ['VisitEcho', 'paracetamol', 'tablet', 'follow-up'],
        },
    }


def wispr_text(data):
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


async def receive_wispr_message(socket):
    message = json.loads(await socket.recv())
    if not isinstance(message, dict) or message.get('status') == 'error':
        raise SpeechUnavailable
    return message


async def feed_decoder(decoder, chunks):
    pipe_open = True
    try:
        while (chunk := await chunks.get()) is not None:
            if pipe_open:
                try:
                    decoder.stdin.write(chunk)
                    await decoder.stdin.drain()
                except (BrokenPipeError, ConnectionResetError):
                    # A duration-limited decoder may exit before the browser sends Stop.
                    pipe_open = False
    finally:
        decoder.stdin.close()


async def send_wispr_audio(socket, media_type, chunks, committed):
    decoder = await asyncio.create_subprocess_exec(
        *audio_decode_command(media_type), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    feeder = asyncio.create_task(feed_decoder(decoder, chunks))
    position = 0
    try:
        while True:
            try:
                packet = await decoder.stdout.readexactly(PACKET_BYTES)
            except asyncio.IncompleteReadError as incomplete:
                packet = incomplete.partial
            if not packet:
                break
            # The last packet is padded so that every append uses the same duration.
            packet = packet.ljust(PACKET_BYTES, b'\0')
            sum_squares = sum(sample * sample for sample, in struct.iter_unpack('<h', packet))
            volume = math.sqrt(sum_squares / SAMPLE_RATE / PACKET_DURATION) / 32768
            await socket.send(json.dumps({
                'type': 'append', 'position': position,
                'audio_packets': {
                    'packets': [base64.b64encode(packet).decode('ascii')], 'volumes': [volume],
                    'packet_duration': PACKET_DURATION, 'audio_encoding': 'wav', 'byte_encoding': 'base64',
                },
            }))
            position += 1
        if await decoder.wait() != 0 or not position:
            raise SpeechUnavailable
        await feeder
        committed.set()
        await socket.send(json.dumps({'type': 'commit', 'total_packets': position}))
    finally:
        if decoder.returncode is None:
            try:
                decoder.kill()
            except ProcessLookupError:
                pass
        feeder.cancel()
        await asyncio.gather(feeder, return_exceptions=True)
        # Drain the pipe so wait() can finish if the writer failed or was cancelled.
        await decoder.stdout.read()
        await decoder.wait()


async def receive_wispr_text(socket, committed, on_partial):
    while True:
        message = await receive_wispr_message(socket)
        if message.get('status') != 'text':
            continue
        text, language, verbatim = wispr_text(message.get('body'))
        if message.get('final') is True:
            if not committed.is_set():
                continue
            if not text:
                raise SpeechUnavailable
            return text, language, 'wispr', verbatim
        if text and not committed.is_set():
            await on_partial(text, language)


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
        self.wispr_ws_endpoint = os.getenv('WISPR_FLOW_WS_ENDPOINT', 'wss://platform-api.wisprflow.ai/api/v1/dash/ws')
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
        payload = {
            'audio': base64.b64encode(wispr_wav(audio, media_type)).decode('ascii'),
            **wispr_payload(context),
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
        return wispr_text(data)

    async def stream_wispr(self, media_type, context, chunks, on_partial):
        """Relay browser audio to Wispr and return only the committed transcript."""
        if self.active_stt_provider != 'wispr' or not self.wispr_key or media_type not in SUPPORTED_AUDIO:
            raise SpeechUnavailable
        separator = '&' if '?' in self.wispr_ws_endpoint else '?'
        uri = f'{self.wispr_ws_endpoint}{separator}api_key={quote(f"Bearer {self.wispr_key}", safe="")}'
        try:
            async with connect(uri, open_timeout=2, close_timeout=1, max_size=32_768, logger=WISPR_SOCKET_LOGGER) as socket:
                async with asyncio.timeout(2):
                    await socket.send(json.dumps({'type': 'auth', 'access_token': self.wispr_key, **wispr_payload(context)}))
                    while (await receive_wispr_message(socket)).get('status') != 'auth':
                        pass
                committed = asyncio.Event()
                sender = asyncio.create_task(send_wispr_audio(socket, media_type, chunks, committed))
                receiver = asyncio.create_task(receive_wispr_text(socket, committed, on_partial))
                try:
                    await asyncio.wait((sender, receiver), return_when=asyncio.FIRST_COMPLETED)
                    if receiver.done():
                        receiver.result()
                    await sender
                    return await asyncio.wait_for(receiver, timeout=5)
                finally:
                    sender.cancel()
                    receiver.cancel()
                    await asyncio.gather(sender, receiver, return_exceptions=True)
        except TimeoutError:
            raise SpeechTimeout from None
        except (OSError, ValueError, WebSocketException):
            raise SpeechUnavailable from None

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
