from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import logging
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4
import wave

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.speech import Speech


@pytest.fixture
def db_path():
    path = Path(__file__).with_name(f'visit-test-{uuid4().hex}.sqlite3')
    try:
        yield path
    finally:
        for suffix in ('', '-wal', '-shm'):
            Path(str(path) + suffix).unlink(missing_ok=True)


@pytest.fixture
def client(db_path):
    app = create_app(db_path=db_path, speech_mode='fixture')
    with TestClient(app) as test_client:
        yield test_client


def staff(client, password='visitecho-local'):
    response = client.post('/api/staff/login', json={'password': password})
    assert response.status_code == 200, response.text
    return {'Authorization': f"Bearer {response.json()['token']}"}


def invite(client, headers):
    result = client.post('/api/staff/visits', json={}, headers=headers)
    assert result.status_code == 200, result.text
    visit = result.json()
    return visit, f"/api/patient/{visit['patient_token']}"


def send(client, url, payload=None, headers=None):
    result = client.post(url, json=payload or {}, headers=headers)
    assert result.status_code == 200, result.text
    return result.json()


def plan_ready_for_teach_back(client, headers, assisted=False):
    invitation = send(client, '/api/staff/visits', {'assisted': assisted}, headers)
    patient = f"/api/patient/{invitation['patient_token']}"
    visit_url = f"/api/staff/visits/{invitation['id']}"
    send(client, patient + '/consent', {'action': 'accept', 'person': 'caregiver' if assisted else 'patient'})
    for text in ('A mild cough', 'Three days', 'Mild', 'No other symptoms', 'None', 'None', 'None'):
        send(client, patient + '/intake', {'text': text})
    items = [{'title': 'Follow-up', 'source': 'Visit scheduling note', 'text': 'Return Thursday at 9 AM.', 'timing': 'Thursday at 9 AM', 'critical': True}]
    draft = send(client, visit_url + '/plan', {'action': 'save', 'items': items}, headers)['draft']
    return patient, visit_url, draft['version']


def test_consent_is_atomic_and_stale_decline_is_harmless(client):
    headers = staff(client)
    invitation, patient = invite(client, headers)
    assert client.get('/api/staff/visits', headers=headers).json()['visits'] == []
    assert client.post(f'{patient}/intake', json={'text': 'hello'}).status_code == 409
    with ThreadPoolExecutor(2) as pool:
        attempts = list(pool.map(lambda _: send(client, patient + '/consent', {
            'action': 'accept', 'language': 'te', 'method': 'tap',
        }), range(2)))
    assert {a['id'] for a in attempts} == {invitation['id']}
    assert attempts[0]['consent'] == attempts[1]['consent']
    assert send(client, patient + '/consent', {'action': 'decline'})['status'] == 'intake'
    assert client.get(patient).json()['prompt']['language'] == 'te'


def test_urgent_review_acknowledgement_and_resume(client):
    headers = staff(client)
    invitation, patient = invite(client, headers)
    send(client, patient + '/consent', {'action': 'accept'})
    assert send(client, patient + '/intake', {'text': 'I cannot breathe', 'operation_id': 'urgent'})['status'] == 'urgent'
    visit_url = '/api/staff/visits/' + invitation['id']
    assert client.get('/api/staff/visits', headers=headers).json()['visits'][0]['status'] == 'urgent'
    assert send(client, visit_url + '/handoff', {'action': 'acknowledge'}, headers)['status'] == 'urgent'
    assert send(client, visit_url + '/handoff', {'action': 'resume'}, headers)['status'] == 'intake'
    assert send(client, patient + '/intake', {'text': 'I cannot breathe', 'operation_id': 'urgent'})['status'] == 'intake'


@pytest.mark.parametrize(('answer', 'status'), [
    ('No chest pain yesterday and now I have chest pain', 'urgent'),
    ('No chest pain yesterday and now no chest pain', 'intake'),
    ('No chest pain or shortness of breath', 'intake'),
])
def test_urgent_match_honors_a_new_time_clause(client, answer, status):
    _, patient = invite(client, staff(client))
    send(client, patient + '/consent', {'action': 'accept'})
    assert send(client, patient + '/intake', {'text': answer})['status'] == status


def test_uvicorn_logs_redact_private_websocket_path(client, caplog):
    logger = logging.getLogger('uvicorn.error')
    with caplog.at_level(logging.INFO, logger=logger.name):
        logger.info('%s - "WebSocket %s" [accepted]', '127.0.0.1:8080', '/api/patient/synthetic-token/speech/stream')
        logger.info('Application startup complete.')
    assert caplog.messages == [
        '127.0.0.1:8080 - "WebSocket /api/patient/[redacted]/speech/stream" [accepted]',
        'Application startup complete.',
    ]


def test_plan_review_share_version_and_delete(client):
    headers = staff(client)
    invitation, patient = invite(client, headers)
    send(client, patient + '/consent', {'action': 'accept'})
    visit_url = '/api/staff/visits/' + invitation['id']
    for text in ('A mild cough', 'Three days', 'Mild', 'No other symptoms', 'None', 'None', 'None'):
        visit = send(client, patient + '/intake', {'text': text})
    assert visit['status'] == 'consult'
    items = [{'title': 'Follow-up', 'text': 'Return Thursday at 9 AM.', 'timing': 'Thursday at 9 AM', 'critical': True}]
    draft = send(client, visit_url + '/plan', {'action': 'save', 'items': items}, headers)['draft']
    assert client.get(patient).json()['plan'] is None
    plan = send(client, visit_url + '/plan', {'action': 'confirm', 'version': draft['version']}, headers)['plan']
    for _ in range(3):
        outcome = send(client, patient + '/teach-back', {'text': 'Thursday', 'version': plan['version']})
    assert outcome['status'] == 'review'
    assert client.post(patient + '/share', json={'action': 'create'}).status_code == 409
    send(client, visit_url + '/resolve', {'reason': 'Reviewed the appointment time in person.'}, headers)
    share = send(client, patient + '/share', {'action': 'create'})['share']
    caregiver = '/api' + share['url']
    recap = client.get(caregiver).json()
    assert 'intake' not in recap and 'teach_back' not in recap
    assert 'source' not in recap['plan']['items'][0]
    revised = send(client, visit_url + '/plan', {'action': 'save', 'items': items}, headers)['draft']
    send(client, visit_url + '/plan', {'action': 'confirm', 'version': revised['version']}, headers)
    assert client.get(caregiver).status_code == 404
    assert client.post(patient + '/teach-back', json={'text': 'Thursday', 'version': plan['version']}).status_code == 409
    assert client.post(patient + '/delete', json={}).status_code == 422
    assert send(client, patient + '/delete', {'confirm': True})['status'] == 'deleted'
    assert client.get(patient).json() == {'status': 'deleted'}
    assert client.get(visit_url, headers=headers).status_code == 404


def test_fixture_speech_consent_translation_and_unusable_result(client):
    headers = staff(client)
    _, patient = invite(client, headers)
    proof = client.post(patient + '/speech', data={'purpose': 'consent', 'scenario': 'affirmative', 'language': 'hi'}).json()
    assert proof['consent_action'] == 'accept'
    assert proof['transcript'] == ''
    consent = send(client, patient + '/consent', {'action': 'accept', 'method': 'voice', 'language': 'hi', 'operation_id': proof['operation_id']})
    assert consent['consent']['method'] == 'voice'
    speech = client.post(patient + '/speech', data={'scenario': 'telugu-english', 'purpose': 'intake', 'prompt': 'complaint'}).json()
    result = send(client, patient + '/intake', {'text': speech['text'], 'speech_id': speech['speech_id'], 'prompt': 'complaint'})
    assert result['prompt']['language'] == 'te'
    assert result['prompt']['translations']['hi']
    assert result['intake'][0]['translation'] == 'I have had a mild cough for three days.'
    assert result['intake'][0]['source'] == 'Speech service transcript'
    empty = client.post(patient + '/speech', data={'scenario': 'empty'}).json()
    assert empty['captured'] is False
    result = client.post(patient + '/speech', data={'scenario': 'timeout'}).json()
    assert result['issue'] == 'provider-timeout'
    assert result['visit']['status'] == 'urgent'


def test_recording_arriving_after_a_confirmed_answer_cannot_overwrite_it(db_path):
    entered = Event()
    release = Event()

    class DelayedSpeech(Speech):
        def transcribe(self, *_args):
            entered.set()
            if not release.wait(timeout=3):
                raise RuntimeError('Test did not release the transcription')
            return 'I cannot breathe', 'en'

    with TestClient(create_app(db_path=db_path, speech_mode='fixture', adapter=DelayedSpeech('fixture', ''))) as client:
        _, patient = invite(client, staff(client))
        send(client, patient + '/consent', {'action': 'accept'})
        with ThreadPoolExecutor(1) as pool:
            slow = pool.submit(client.post, patient + '/speech', data={'purpose': 'intake', 'prompt': 'complaint'})
            try:
                assert entered.wait(timeout=2)
                send(client, patient + '/intake', {'text': 'Mild cough', 'prompt': 'complaint', 'operation_id': 'typed'})
            finally:
                release.set()
            assert slow.result(timeout=3).status_code == 409
        latest = client.get(patient).json()
        assert latest['status'] == 'intake'
        assert [entry['text'] for entry in latest['intake']] == ['Mild cough']


def test_assisted_consent_nurse_plan_permission_and_home_question(db_path, monkeypatch):
    monkeypatch.setenv('VISITECHO_NURSE_PASSWORD', 'test-nurse')
    with TestClient(create_app(db_path=db_path, speech_mode='fixture')) as other:
        headers = staff(other)
        nurse = staff(other, 'test-nurse')
        _, unassisted = invite(other, headers)
        assert other.post(unassisted + '/consent', json={'action': 'accept', 'person': 'caregiver'}).status_code == 403
        patient, visit_url, version = plan_ready_for_teach_back(other, nurse, assisted=True)
        body = {'action': 'confirm', 'version': version}
        assert other.post(visit_url + '/plan', json=body, headers=nurse).status_code == 403
        send(other, visit_url + '/plan', body, headers)
        result = send(other, patient + '/teach-back', {'text': 'Return Thursday at 9 AM.', 'speaker': 'caregiver', 'version': version})
        assert result['status'] == 'complete'
        assert result['teach_back']['results'][0]['speaker'] == 'caregiver'
        question = send(other, patient + '/question', {'text': 'Should I go sooner?', 'context': 'clinic', 'request_staff': True})
        assert question == {'answer': 'Please contact the clinic about this question.', 'item': None, 'staff_requested': False}


def test_persisted_audio_range_authorization_and_revocation_across_restart(db_path):
    snapshot = BytesIO()
    with wave.open(snapshot, 'wb') as frames:
        frames.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
        frames.writeframes(b'\x00\x00' * 160)

    class FixtureAudio(Speech):
        def synthesize(self, _text, _language):
            return snapshot.getvalue()

    def application():
        return create_app(db_path=db_path, speech_mode='fixture', adapter=FixtureAudio('fixture', ''))

    with TestClient(application()) as client:
        headers = staff(client)
        patient, visit_url, version = plan_ready_for_teach_back(client, headers)
        send(client, visit_url + '/plan', {'action': 'confirm', 'version': version}, headers)
        cutoff = monotonic() + 3
        while not (audio := client.get(patient).json()['plan']['audio_url']) and monotonic() < cutoff:
            sleep(0.05)
        assert audio
        send(client, patient + '/teach-back', {'text': 'Return Thursday at 9 AM.', 'version': version})
        recap = '/api' + send(client, patient + '/share', {'action': 'create'})['share']['url']
        caregiver_audio = client.get(recap).json()['plan']['audio_url']
        segment = client.get(caregiver_audio, headers={'Range': 'bytes=0-3'})
        assert segment.status_code == 206 and segment.content == b'RIFF'
        assert segment.headers['Cache-Control'] == 'private, no-store'
        _, different_patient = invite(client, headers)
        send(client, different_patient + '/consent', {'action': 'accept'})
        assert client.get(f'{different_patient}/audio/{version}', headers={'Range': 'bytes=0-3'}).status_code == 404

    with TestClient(application()) as client:
        assert client.get(caregiver_audio).content == snapshot.getvalue()
        send(client, patient + '/share', {'action': 'revoke'})
        assert client.get(caregiver_audio, headers={'Range': 'bytes=0-3'}).status_code == 404
        assert client.get(audio, headers={'Range': 'bytes=0-3'}).content == b'RIFF'
        replacement = send(client, visit_url + '/replace', headers=headers)['patient_token']
        assert client.get(audio).status_code == 404
        assert client.get(f'/api/patient/{replacement}/audio/{version}').status_code == 200


def test_invalid_hosted_configuration_is_rejected(db_path):
    with pytest.raises(ValueError, match='disables fixture'):
        create_app(db_path=db_path, mode='hosted', speech_mode='fixture', password='password with length')
    with pytest.raises(ValueError, match='unique staff password'):
        create_app(db_path=db_path, mode='hosted', speech_mode='disabled', password='visitecho-local')


def test_wispr_flow_adapter_and_verbatim_preservation(monkeypatch):
    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {'raw_text': 'uh I have mild cough for 3 days', 'text': 'I have a mild cough for 3 days.', 'detected_language': 'en-IN'}

    monkeypatch.setattr('app.services.speech.httpx.post', lambda *args, **kwargs: FakeResp())
    adapter = Speech('real', '', wispr_key='test-wispr-key', provider='wispr')
    assert adapter.active_stt_provider == 'wispr'
    transcript, lang = adapter.transcribe(b'RIFF\x00\x00\x00\x00WAVE', 'audio/wav', None, {'language': 'en'})
    assert transcript == 'uh I have mild cough for 3 days'
    assert lang == 'en'


def test_websocket_speech_stream_and_clinical_ai(client):
    from app.services.clinical_ai import ClinicalAI

    headers = staff(client)
    visit, patient = invite(client, headers)
    send(client, patient + '/consent', {'action': 'accept'})

    with client.websocket_connect(f'{patient}/speech/stream') as ws:
        ws.send_json({'type': 'start', 'language': 'en', 'purpose': 'intake', 'prompt': 'complaint', 'scenario': 'routine'})
        ws.send_bytes(b'\x1a\x45\xdf\xa3' + b'\x00' * 16)
        partial = ws.receive_json()
        assert partial['type'] == 'partial' and partial['bytes_received'] > 0
        ws.send_json({'type': 'stop'})
        final = ws.receive_json()
        assert final['type'] == 'final' and final['captured'] is True and final['speech_id']

    ai = ClinicalAI()
    slots = ai.extract_intake_slots('I have a mild cough for 3 days', 'complaint', [])
    assert slots['complaint'] == 'I have a mild cough for 3 days'
    assert slots['duration'] == '3 days'
    assert slots['severity'] == 'Mild'

    item = {'id': 'med1', 'title': 'Paracetamol', 'text': 'Take 2 tablets twice daily after meals.', 'dose': '2 tablets', 'timing': 'twice daily after meals', 'follow_up': '', 'critical': True}
    status_ok, _, _ = ai.evaluate_teach_back(item, '2 pills morning and night after food', 'fixture')
    assert status_ok == 'partial'
    assert ai.evaluate_teach_back(item, 'Take 20 tablets twice daily before meals.', 'real')[0] != 'understood'
    status_miss, _, re_exp = ai.evaluate_teach_back(item, 'Take 2 pills', 'fixture')
    assert status_miss == 'partial' and re_exp

    staff_detail = client.get(f"/api/staff/visits/{visit['id']}", headers=headers).json()
    assert staff_detail['doctor_summary']['disclaimer'] == 'Patient-reported information, not a diagnosis.'


def test_stream_empty_fixture_matches_upload(client):
    _, patient = invite(client, staff(client))
    send(client, patient + '/consent', {'action': 'accept'})
    with client.websocket_connect(f'{patient}/speech/stream') as ws:
        ws.send_json({'type': 'start', 'language': 'en', 'scenario': 'empty'})
        ws.send_json({'type': 'stop'})
        result = ws.receive_json()
    assert result['type'] == 'final'
    assert result['captured'] is False
