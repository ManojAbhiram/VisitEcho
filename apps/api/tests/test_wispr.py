import asyncio
import base64
import io
import json
import shutil
import subprocess
import wave

import pytest

from app.services.speech import Speech, SpeechUnavailable


@pytest.fixture(scope='module')
def webm():
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        pytest.skip('ffmpeg is required for the browser audio conversion test')
    return subprocess.run([
        ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i',
        'sine=frequency=440:sample_rate=48000:duration=4', '-c:a', 'libopus',
        '-cluster_time_limit', '500', '-live', '1', '-f', 'webm', 'pipe:1',
    ], capture_output=True, check=True, timeout=10).stdout


def test_wispr_rest_converts_browser_recording(monkeypatch, webm):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'text': 'Mild cough', 'detected_language': 'en'}

    def post(url, *, headers, json, timeout):
        assert url == 'https://wispr.test/api'
        assert headers['Authorization'] == 'Bearer mock-key'
        assert json['language'] == ['te', 'en', 'hi']
        assert json['context']['app']['type'] == 'other'
        with wave.open(io.BytesIO(base64.b64decode(json['audio']))) as decoded:
            assert (decoded.getnchannels(), decoded.getsampwidth(), decoded.getframerate()) == (1, 2, 16000)
            assert 63000 <= decoded.getnframes() <= 65000
        return Response()

    monkeypatch.setattr('app.services.speech.httpx.post', post)
    speech = Speech('real', wispr_key='mock-key', wispr_endpoint='https://wispr.test/api', provider='wispr')
    result = speech.transcribe_with_source(webm, 'audio/webm', None, {'language': 'te'})
    assert result == ('Mild cough', 'en', 'wispr', False)


def test_wispr_streams_audio_and_partials_before_stop(monkeypatch, webm):
    async def exercise():
        replies = asyncio.Queue()
        audio = asyncio.Queue()
        preview = asyncio.Event()
        packets = []
        closed = False

        class Connection:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                nonlocal closed
                closed = True

            async def send(self, frame):
                message = json.loads(frame)
                if message['type'] == 'auth':
                    assert message['language'] == ['hi', 'en', 'te']
                    await replies.put({'status': 'auth'})
                elif message['type'] == 'append':
                    assert message['position'] == len(packets)
                    content = message['audio_packets']
                    assert content['audio_encoding'] == 'wav'
                    assert content['byte_encoding'] == 'base64'
                    sample_data = base64.b64decode(content['packets'][0], validate=True)
                    assert len(sample_data) == int(32000 * content['packet_duration'])
                    assert not sample_data.startswith(b'RIFF')
                    packets.append(sample_data)
                    if len(packets) == 1:
                        await replies.put({'status': 'text', 'final': False, 'body': {'text': 'Mild', 'detected_language': 'en'}})
                elif message['type'] == 'commit':
                    assert message['total_packets'] == len(packets)
                    assert len(packets) >= 4
                    await replies.put({'status': 'text', 'final': True, 'body': {
                        'raw_text': 'Uh, mild cough', 'text': 'Mild cough', 'detected_language': 'en-IN',
                    }})
                else:
                    pytest.fail(f"Unexpected frame {message['type']}")

            async def recv(self):
                return json.dumps(await replies.get())

        def connect(url, **options):
            assert url == 'wss://platform-api.wisprflow.ai/api/v1/dash/ws?api_key=Bearer%20mock-key'
            return Connection()

        async def partial(text, language):
            assert (text, language) == ('Mild', 'en')
            preview.set()

        monkeypatch.delenv('WISPR_FLOW_WS_ENDPOINT', raising=False)
        monkeypatch.setattr('app.services.speech.connect', connect)
        speech = Speech('real', wispr_key='mock-key', provider='wispr')
        task = asyncio.create_task(speech.stream_wispr('audio/webm', {'language': 'hi'}, audio, partial))
        try:
            await audio.put(webm[:len(webm) // 2])
            await asyncio.wait_for(preview.wait(), 5)
            await audio.put(webm[len(webm) // 2:])
            await audio.put(None)
            assert await asyncio.wait_for(task, 5) == ('Uh, mild cough', 'en', 'wispr', True)
            assert closed
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    asyncio.run(exercise())


def test_malformed_capture_is_not_sent_to_wispr(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('Malformed capture should fail before reaching Wispr')

    monkeypatch.setattr('app.services.speech.httpx.post', unexpected)
    speech = Speech('real', wispr_key='mock-key', provider='wispr')
    with pytest.raises(SpeechUnavailable):
        speech.transcribe_wispr(b'RIFF\x00\x00\x00\x00WAVE', 'audio/wav', {'language': 'en'})
