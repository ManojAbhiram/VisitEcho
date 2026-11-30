import asyncio
import hmac
import logging
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, Header, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.formparsers import MultiPartParser
from starlette.staticfiles import StaticFiles

from .core import domain as d
from .db.store import Store, digest, token
from .services.clinical_ai import ClinicalAI, build_doctor_summary
from .services.speech import MAX_CAPTURE_BYTES, MAX_JOB_ATTEMPTS, SUPPORTED_AUDIO, Speech, SpeechTimeout, SpeechUnavailable, process_audio_job, valid_audio_header


log = logging.getLogger('visitecho')
PRIVATE = {'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'}
LOCAL_PASSWORD = 'visitecho-local'
MAX_REQUEST_BYTES = MAX_CAPTURE_BYTES + 65536
PRIVATE_PATH = re.compile(r'(/api/(?:patient|caregiver|recap)/)[^/\s?"\']+')


def redact_private_path(record):
    message, matches = PRIVATE_PATH.subn(r'\g<1>[redacted]', record.getMessage())
    if matches:
        record.msg = message
        record.args = ()
    return True


class BoundedRequestBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] != 'POST' or not scope['path'].startswith('/api/'):
            await self.app(scope, receive, send)
            return
        chunks = []
        received = 0
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            received += len(message.get('body', b''))
            if received > MAX_REQUEST_BYTES:
                issue = Problem(413, 'body-too-large', 'The request exceeds the upload limit.', 'Record a shorter answer or type it.')
                await JSONResponse(issue.payload, 413, headers=PRIVATE)(scope, receive, send)
                return
            chunks.append(message)
            if not message.get('more_body', False):
                break
        buffered = iter(chunks)

        async def repeat_message():
            result = next(buffered, None)
            return result if result is not None else await receive()

        await self.app(scope, repeat_message, send)


class Problem(Exception):
    def __init__(self, status, kind, detail, next_action):
        self.payload = {'status': status, 'type': kind, 'detail': detail, 'next_action': next_action}


def forbidden():
    return Problem(403, 'permission-denied', 'This staff session lacks permission for that action.', 'Ask an authorized clinician.')


def missing():
    return Problem(404, 'access-unavailable', 'This link or visit is unavailable.', 'Contact the clinic for a current link.')


def conflict(detail='The visit has changed since you opened it.'):
    return Problem(409, 'state-conflict', detail, 'Reload the current visit before trying again.')


def check_version(value, actual):
    if value is not None and value != actual:
        raise conflict('A newer plan version is available.')


def plan_view(db, visit, base, role):
    plan = visit['plan']
    if not plan:
        return None
    job = Store.audio_job(db, visit)
    result = {**plan, 'audio_status': job['status'] if job else 'failed', 'audio_url': None}
    if job and job['status'] == 'ready' and base:
        result['audio_url'] = f"{base}/audio/{plan['version']}"
    if role != 'staff':
        result['items'] = [{key: value for key, value in item.items() if key != 'source'} for item in plan['items']]
        result.pop('confirmed_by', None)
    return result


def public_visit(db, visit, settings, role, patient_secret=None, summary=False):
    view = {key: visit[key] for key in ('id', 'reference', 'name', 'language', 'created_at', 'updated_at')}
    view.update(status=d.status(visit), assisted=visit.get('assisted', False), simulated_speech=settings['speech_mode'] == 'fixture')
    if summary:
        view['alert'] = visit['alert']
        return view
    plan_base = f'/api/patient/{patient_secret}' if patient_secret else None
    share = visit['share'] if visit['share'] and visit['share']['expires_at'] > d.timestamp() else None
    review = visit['teach_back']
    if role == 'patient':
        share = {key: share[key] for key in ('url', 'expires_at')} if share else None
        review = {**review, 'resolution': bool(review['resolution'])}
    else:
        share = None
    alert = visit['alert']
    if role == 'patient' and alert:
        alert = {key: alert[key] for key in ('status', 'reason', 'created_at')}
    view.update(
        prompt=d.current_prompt(visit) if view['status'] == 'intake' else None,
        intake=visit['intake'], alert=alert, plan=plan_view(db, visit, plan_base, role),
        draft=visit['draft'] if role == 'staff' else None, teach_back=review, share=share, consent=visit['consent'],
        staff_question=visit['staff_question'] if role == 'staff' else bool(visit['staff_question']),
        missing_fields=d.missing_intake_fields(visit),
        doctor_summary=build_doctor_summary(visit) if role == 'staff' else None,
    )
    return view


def invitation_view(invitation, secret, settings, role):
    language = 'en'
    result = {
        'id': invitation['id'], 'reference': invitation['reference'], 'name': '', 'assisted': bool(invitation['assisted']),
        'status': invitation['status'], 'language': language, 'prompt': None, 'intake': [],
        'alert': None, 'plan': None, 'draft': None, 'teach_back': d.new_teach_back(), 'share': None,
        'consent': None, 'simulated_speech': settings['speech_mode'] == 'fixture',
        'expires_at': invitation['expires_at'],
    }
    if role == 'staff':
        result.update(patient_token=secret, patient_url=f'/visit/{secret}')
    return result


def staff_profile(role):
    return {'name': 'Demo clinician' if role == 'clinician' else 'Demo nurse', 'role': role, 'can_confirm': role == 'clinician'}


def active_visit(store, db, visit_id):
    visit = store.visit(db, visit_id)
    if not visit:
        raise missing()
    return visit


def patient_state(store, db, secret):
    invitation = store.invitation(db, secret)
    if not invitation or invitation['expires_at'] <= d.timestamp():
        raise missing()
    visit = store.visit(db, invitation['id']) if invitation['status'] == 'accepted' else None
    return invitation, visit


def patient_visit(store, db, secret):
    invitation, visit = patient_state(store, db, secret)
    if not visit:
        if invitation['status'] in ('deleted', 'declined'):
            raise missing()
        raise conflict('Accept the consent prompt before starting intake.')
    return visit


def operation_replayed(visit, kind, operation_id):
    return operation_id and f'{kind}:{operation_id}' in visit['operations']


def record_operation(visit, kind, operation_id):
    visit['state_revision'] += 1
    if operation_id:
        visit['operations'][f'{kind}:{operation_id}'] = visit['state_revision']


def expected_speech(visit, purpose, speech_id):
    if not speech_id:
        return None
    result = visit.get('speech_pending')
    if not result or result['id'] != speech_id or result['purpose'] != purpose or result['revision'] != visit['state_revision']:
        raise conflict('This speech result belongs to an earlier step.')
    visit.pop('speech_pending')
    return result


def set_urgent(visit, reason, transcript=None, language=None):
    visit['alert'] = {'status': 'open', 'reason': reason, 'created_at': d.timestamp()}
    if transcript:
        visit['alert'].update(transcript=transcript, language=language, source='Speech service transcript')


def media(data, range_value):
    length = len(data)
    headers = {'Accept-Ranges': 'bytes'}
    if not range_value:
        return Response(data, media_type='audio/wav', headers=headers)
    matched = re.fullmatch(r'bytes=(\d{0,20})-(\d{0,20})', range_value)
    if not matched or not any(matched.groups()):
        return Response(status_code=416, headers={**headers, 'Content-Range': f'bytes */{length}'})
    first, last = matched.groups()
    start = int(first) if first else max(0, length - int(last))
    end = min(length - 1, int(last)) if first and last else length - 1
    if not 0 <= start <= end < length:
        return Response(status_code=416, headers={**headers, 'Content-Range': f'bytes */{length}'})
    return Response(data[start:end + 1], status_code=206, media_type='audio/wav', headers={
        **headers, 'Content-Range': f'bytes {start}-{end}/{length}',
    })


def create_app(*, db_path=None, mode=None, speech_mode=None, password=None, adapter=None):
    mode = mode or os.getenv('VISITECHO_MODE', 'local')
    speech_mode = speech_mode or os.getenv('VISITECHO_SPEECH_MODE', 'disabled')
    staff_password = password or os.getenv('VISITECHO_STAFF_PASSWORD') or (LOCAL_PASSWORD if mode == 'local' else '')
    nurse_password = os.getenv('VISITECHO_NURSE_PASSWORD', '')
    credential = os.getenv('VISITECHO_SARVAM_API_KEY', '')
    wispr_key = os.getenv('WISPR_FLOW_API_KEY', '')
    if mode not in ('local', 'hosted') or speech_mode not in ('fixture', 'disabled', 'real'):
        raise ValueError('Invalid VisitEcho mode or speech mode.')
    if mode == 'hosted' and (speech_mode == 'fixture' or staff_password == LOCAL_PASSWORD or len(staff_password) < 16):
        raise ValueError('Hosted mode requires a unique staff password of at least 16 characters and disables fixture speech.')
    if speech_mode == 'real' and not (credential or wispr_key) and adapter is None:
        raise ValueError('Real speech requires WISPR_FLOW_API_KEY or VISITECHO_SARVAM_API_KEY.')
    if mode == 'hosted' and nurse_password and (len(nurse_password) < 16 or nurse_password == LOCAL_PASSWORD or nurse_password == staff_password):
        raise ValueError('Hosted mode requires a distinct nurse password of at least 16 characters.')
    store = Store(db_path or os.getenv('VISITECHO_DB') or '.local/visitecho.sqlite3')
    speech = adapter or Speech(speech_mode, credential, wispr_key=wispr_key)
    ai = ClinicalAI()
    settings = {
        'mode': mode,
        'speech_mode': speech_mode,
        'simulated_speech': speech_mode == 'fixture',
        'speech_provider': getattr(speech, 'active_stt_provider', speech_mode),
    }
    voice_proof = secrets.token_bytes(32)

    async def audio_worker(stop):
        while not stop.is_set():
            try:
                await run_in_threadpool(process_audio_job, store, speech)
            except Exception:
                log.error('Audio worker failed, correlation=%s', token()[:12])
            try:
                await asyncio.wait_for(stop.wait(), timeout=0.25)
            except TimeoutError:
                pass

    @asynccontextmanager
    async def lifespan(_app):
        store.initialize()
        # Prevent routine access logs from recording signed URLs for any role.
        logging.getLogger('uvicorn.access').disabled = True
        # Uvicorn logs WebSocket handshakes separately from HTTP access.
        logging.getLogger('uvicorn.error').addFilter(redact_private_path)
        stop = asyncio.Event()
        worker = asyncio.create_task(audio_worker(stop)) if speech_mode != 'disabled' else None
        try:
            yield
        finally:
            stop.set()
            if worker:
                await worker

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    # The request envelope below keeps multipart capture below the spool threshold.
    MultiPartParser.spool_max_size = MAX_REQUEST_BYTES
    app.add_middleware(BoundedRequestBody)

    @app.middleware('http')
    async def response_headers(request, call_next):
        try:
            response = await call_next(request)
        except sqlite3.OperationalError:
            correlation = token()[:12]
            log.warning('Storage unavailable, correlation=%s', correlation)
            response = JSONResponse({**Problem(503, 'storage-unavailable', 'Visit storage is temporarily unavailable.', 'Reload the visit before retrying a write.').payload, 'correlation_id': correlation}, 503)
        except Exception:
            correlation = token()[:12]
            log.error('Unexpected request failure, correlation=%s', correlation)
            response = JSONResponse({**Problem(500, 'unexpected-error', 'The request could not be completed.', 'Reload to check the current visit before retrying.').payload, 'correlation_id': correlation}, 500)
        if '/assets/' not in request.url.path:
            response.headers.update(PRIVATE)
        return response

    @app.exception_handler(Problem)
    async def problem_response(_request, exc):
        return JSONResponse(exc.payload, status_code=exc.payload['status'], headers=PRIVATE)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exc):
        return await problem_response(_request, Problem(422, 'invalid-request', 'Some information is missing or invalid.', 'Check the form or reload the current visit.'))

    @app.exception_handler(StarletteHTTPException)
    async def framework_error(request, exc):
        return await problem_response(request, Problem(exc.status_code, 'request-unavailable', 'This request could not be processed.', 'Reload and try again.'))

    def staff_access(authorization: str | None = Header(default=None)):
        prefix, _, secret = (authorization or '').partition(' ')
        if prefix.casefold() == 'bearer' and secret and len(secret) < 256:
            with store.connect() as db:
                session = db.execute('SELECT role FROM staff_sessions WHERE token_hash=? AND expires_at > ?', (digest(secret), d.timestamp())).fetchone()
            if session:
                return {'secret': secret, **staff_profile(session['role'])}
        raise Problem(401, 'staff-sign-in-required', 'Sign in with an authorized staff account.', 'Return to staff sign-in.')

    def doctor(staff):
        if not staff['can_confirm']:
            raise forbidden()

    @app.get('/api/health')
    def health():
        with store.connect() as db:
            db.execute('SELECT 1 FROM visits LIMIT 1')
        return {'status': 'ok'}

    @app.get('/api/config')
    def configuration():
        return settings

    @app.post('/api/staff/login')
    def login(body: d.Login):
        supplied = body.password.encode()
        if hmac.compare_digest(supplied, staff_password.encode()):
            role = 'clinician'
        elif nurse_password and hmac.compare_digest(supplied, nurse_password.encode()):
            role = 'nurse'
        else:
            raise Problem(401, 'invalid-staff-credentials', 'The staff sign-in was not accepted.', 'Check the staff credential and try again.')
        secret = token()
        with store.connect(write=True) as db:
            db.execute('DELETE FROM staff_sessions WHERE expires_at <= ?', (d.timestamp(),))
            db.execute('INSERT INTO staff_sessions VALUES (?, ?, ?)', (digest(secret), role, d.timestamp(hours=12)))
        return {'token': secret, 'staff': staff_profile(role)}

    @app.post('/api/staff/logout')
    def logout(staff=Depends(staff_access)):
        with store.connect(write=True) as db:
            db.execute('DELETE FROM staff_sessions WHERE token_hash=?', (digest(staff['secret']),))
        return {'status': 'signed_out'}

    @app.get('/api/staff/visits')
    def queue(_staff=Depends(staff_access)):
        with store.connect() as db:
            rows = db.execute('SELECT id FROM visits ORDER BY priority, priority_at, id LIMIT 100').fetchall()
            return {'visits': [public_visit(db, store.visit(db, row['id']), settings, 'staff', summary=True) for row in rows]}

    @app.get('/api/staff/patients')
    def find_patient(reference: str = Query(min_length=1, max_length=32), _staff=Depends(staff_access)):
        with store.connect() as db:
            prior = db.execute(
                "SELECT id FROM invitations WHERE reference=? AND status='accepted'",
                (reference.strip().upper(),),
            ).fetchone()
            visit = store.visit(db, prior['id']) if prior else None
            record = {'id': visit['id'], 'reference': visit['reference'], 'status': d.status(visit)} if visit else None
            return {'patients': [record] if record else []}

    @app.post('/api/staff/visits')
    def create_visit(body: d.Invitation | None = None, _staff=Depends(staff_access)):
        secret = token()
        visit_id = secrets.token_hex(12)
        reference = 'VE-' + secrets.token_hex(4).upper()
        with store.connect(write=True) as db:
            db.execute('DELETE FROM invitations WHERE expires_at <= ? AND status != ?', (d.timestamp(), 'accepted'))
            db.execute('INSERT INTO invitations VALUES (?, ?, ?, ?, ?, ?)', (digest(secret), visit_id, reference, d.timestamp(hours=24), 'invited', bool(body and body.assisted)))
            return invitation_view(store.invitation(db, secret), secret, settings, 'staff')

    @app.get('/api/staff/visits/{visit_id}')
    def staff_visit(visit_id: str, _staff=Depends(staff_access)):
        with store.connect() as db:
            return public_visit(db, active_visit(store, db, visit_id), settings, 'staff')

    @app.get('/api/patient/{secret}')
    def read_patient(secret: str):
        with store.connect() as db:
            invitation, visit = patient_state(store, db, secret)
            if visit:
                return public_visit(db, visit, settings, 'patient', secret)
            if invitation['status'] == 'deleted':
                return {'status': 'deleted'}
            return invitation_view(invitation, secret, settings, 'patient')

    @app.post('/api/patient/{secret}/consent')
    def consent(secret: str, body: d.Consent):
        with store.connect(write=True) as db:
            invitation, visit = patient_state(store, db, secret)
            if visit:
                return public_visit(db, visit, settings, 'patient', secret)
            if invitation['status'] == 'deleted':
                raise missing()
            if invitation['status'] == 'declined':
                return invitation_view(invitation, secret, settings, 'patient')
            if body.person == 'caregiver' and not invitation['assisted']:
                raise Problem(403, 'caregiver-not-authorized', 'Clinic staff must authorize caregiver consent.', 'Ask the clinic to issue an assisted visit link.')
            if body.method == 'voice':
                message = f'{secret}:{body.action}:{body.language}'.encode()
                if not hmac.compare_digest(body.operation_id or '', hmac.digest(voice_proof, message, 'sha256').hex()):
                    raise conflict('Voice consent could not be confirmed. Use the consent buttons or try again.')
            if body.action == 'decline':
                db.execute("UPDATE invitations SET status='declined' WHERE token_hash=?", (digest(secret),))
                return invitation_view(store.invitation(db, secret), secret, settings, 'patient')
            visit = d.new_visit(invitation, body)
            store.save(db, visit)
            db.execute("UPDATE invitations SET status='accepted', expires_at=? WHERE token_hash=?", (d.timestamp(days=90), digest(secret)))
            return public_visit(db, visit, settings, 'patient', secret)

    @app.post('/api/patient/{secret}/intake')
    def intake(secret: str, body: d.Intake):
        def current_intake(db):
            visit = patient_visit(store, db, secret)
            if operation_replayed(visit, 'intake', body.operation_id):
                return visit, None
            if body.speaker == 'caregiver' and not visit.get('assisted', False):
                raise forbidden()
            prompt = d.current_prompt(visit)
            if d.status(visit) != 'intake' or not prompt or (body.prompt and body.prompt != prompt['id']):
                raise conflict()
            return visit, prompt

        with store.connect() as db:
            snapshot, prompt = current_intake(db)
            if not prompt:
                return public_visit(db, snapshot, settings, 'patient', secret)
            captured = expected_speech(snapshot, 'intake', body.speech_id)
            language = d.text_language(body.text) or (captured and captured['language'])
            urgent = d.urgent_match(body.text)
        translation = None
        if language != 'en' and (not urgent or speech_mode == 'fixture') and hasattr(speech, 'translate'):
            translation = speech.translate(body.text, language)
        answer_language = language or body.language or snapshot['language']
        evidence = {} if urgent else ai.grounded_intake_slots(body.text, prompt['id'])

        with store.connect(write=True) as db:
            visit, prompt = current_intake(db)
            if not prompt:
                return public_visit(db, visit, settings, 'patient', secret)
            if visit['state_revision'] != snapshot['state_revision']:
                raise conflict()
            captured = expected_speech(visit, 'intake', body.speech_id)
            transcript = captured['transcript'] if captured else None
            source = 'verbatim' if (captured and captured.get('verbatim')) else ('Speech service transcript' if transcript else 'Typed answer')
            visit['intake'].append({
                'prompt': prompt['id'], 'text': body.text, 'transcript': transcript, 'source': source,
                'language': answer_language, 'speaker': body.speaker,
                'uncertain': d.ambiguous(body.text) if urgent else prompt['id'] not in evidence,
                'translation': translation, 'slot_evidence': evidence,
            })
            visit['questions_used'] += 1
            next_language = captured['language'] if captured else body.language
            visit['prompt_language'] = next_language or visit['language']
            record_operation(visit, 'intake', body.operation_id)
            if urgent:
                set_urgent(visit, 'Patient-reported concern requires immediate nurse review.')
            if d.current_prompt(visit) is None:
                visit['phase'] = 'consult'
            store.save(db, visit)
            return public_visit(db, visit, settings, 'patient', secret)

    @app.post('/api/staff/visits/{visit_id}/handoff')
    def handoff(visit_id: str, body: d.Handoff, staff=Depends(staff_access)):
        with store.connect(write=True) as db:
            visit = active_visit(store, db, visit_id)
            if d.status(visit) != 'urgent':
                raise conflict('This visit has no open urgent handoff.')
            alert = visit['alert']
            if body.action == 'acknowledge':
                alert.update(status='acknowledged', acknowledged_at=d.timestamp())
            else:
                alert.update(status='resolved', outcome=body.action, resolved_at=d.timestamp(), resolved_by=staff['name'])
                visit['phase'] = 'intake' if body.action == 'resume' and d.current_prompt(visit) else 'consult'
                visit['state_revision'] += 1
            store.save(db, visit)
            return public_visit(db, visit, settings, 'staff')

    @app.post('/api/staff/visits/{visit_id}/plan')
    def change_plan(visit_id: str, body: d.Plan, staff=Depends(staff_access)):
        with store.connect(write=True) as db:
            visit = active_visit(store, db, visit_id)
            if visit['phase'] not in ('consult', 'teach_back', 'complete') or d.status(visit) == 'urgent':
                raise conflict('Complete the intake or handoff before preparing a plan.')
            draft = visit['draft']
            previous = visit['plan']
            if body.action == 'save':
                if not body.items:
                    raise Problem(422, 'plan-empty', 'Add at least one patient-facing instruction.', 'Enter the wording the patient should receive.')
                current = draft or previous
                check_version(body.version, current['version'] if current else None)
                items = [item.model_dump() for item in body.items]
                for number, item in enumerate(items, 1):
                    item['id'] = item['id'] or f'item-{number}'
                    item['title'] = item['title'] or f'Instruction {number}'
                if len({item['id'] for item in items}) != len(items):
                    raise Problem(422, 'duplicate-plan-item', 'Plan instruction identifiers must be unique.', 'Reload and save the instructions again.')
                visit['draft'] = {
                    'version': (current['version'] if current else 0) + 1,
                    'language': body.language or visit['language'], 'items': items,
                    'audio_status': 'unavailable', 'audio_url': None, 'confirmed_at': None, 'confirmed_by': None,
                }
            else:
                doctor(staff)
                if not draft and previous and body.version == previous['version']:
                    return public_visit(db, visit, settings, 'staff')
                if not draft or body.version != draft['version']:
                    raise conflict('Save and review the current draft before confirming it.')
                plan = {**draft, 'confirmed_at': d.timestamp(), 'confirmed_by': staff['name']}
                visit.update(draft=None, plan=plan, phase='teach_back', share=None)
                visit['plans'].append(plan)
                visit['teach_back'] = d.new_teach_back(plan)
                visit['state_revision'] += 1
                db.execute('DELETE FROM caregiver_grants WHERE visit_id=?', (visit_id,))
                db.execute('DELETE FROM audio_jobs WHERE visit_id=?', (visit_id,))
                db.execute('INSERT INTO audio_jobs(visit_id, version, language, status) VALUES (?, ?, ?, ?)', (
                    visit_id, plan['version'], plan['language'], 'pending' if speech_mode != 'disabled' else 'failed',
                ))
            store.save(db, visit)
            return public_visit(db, visit, settings, 'staff')

    @app.post('/api/patient/{secret}/teach-back')
    def teach_back(secret: str, body: d.TeachBack):
        def active_teach_back(db):
            visit = patient_visit(store, db, secret)
            plan = visit['plan']
            check_version(body.version, plan['version'] if plan else None)
            if operation_replayed(visit, 'teach_back', body.operation_id):
                return visit, None, None
            if body.speaker == 'caregiver' and not visit.get('assisted', False):
                raise forbidden()
            review = visit['teach_back']
            current = review['current_item_id']
            if not plan or visit['phase'] != 'teach_back' or review['review_required'] or (body.item_id and body.item_id != current):
                raise conflict('This teach-back step is no longer active.')
            captured = expected_speech(visit, 'teach-back', body.speech_id)
            item = next(item for item in plan['items'] if item['id'] == current)
            return visit, item, captured

        with store.connect() as db:
            snapshot, item, _ = active_teach_back(db)
            if item is None:
                return public_visit(db, snapshot, settings, 'patient', secret)
        language = snapshot['plan']['language']
        result, reason, re_explanation = ai.evaluate_teach_back(item, body.text, speech_mode, language)
        with store.connect(write=True) as db:
            visit, item, captured = active_teach_back(db)
            if item is None:
                return public_visit(db, visit, settings, 'patient', secret)
            if visit['state_revision'] != snapshot['state_revision']:
                raise conflict()
            review = visit['teach_back']
            current = item['id']
            attempt = {
                'item_id': current, 'status': result, 'quote': body.text, 'reason': reason,
                'speaker': body.speaker, 'language': language, 'at': d.timestamp(),
            }
            if re_explanation:
                attempt['re_explanation'] = re_explanation
            if captured:
                attempt['transcript'] = captured['transcript']
                attempt['source'] = 'verbatim' if captured.get('verbatim') else 'Speech service transcript'
            review['attempts'].append(attempt)
            review['results'] = [old for old in review['results'] if old['item_id'] != current] + [attempt]
            record_operation(visit, 'teach_back', body.operation_id)
            if result == 'understood':
                understood = {record['item_id'] for record in review['results'] if record['status'] == 'understood'}
                review['current_item_id'] = next((item['id'] for item in visit['plan']['items'] if item['id'] not in understood), None)
                review['repeat_count'] = 0
                if not review['current_item_id']:
                    visit['phase'] = 'complete'
            elif review['repeat_count'] >= 2:
                review['review_required'] = True
            else:
                review['repeat_count'] += 1
            store.save(db, visit)
            return public_visit(db, visit, settings, 'patient', secret)

    @app.post('/api/staff/visits/{visit_id}/resolve')
    def resolve(visit_id: str, body: d.Resolution, staff=Depends(staff_access)):
        with store.connect(write=True) as db:
            visit = active_visit(store, db, visit_id)
            plan = visit['plan']
            check_version(body.version, plan['version'] if plan else None)
            review = visit['teach_back']
            if plan and review['review_required'] and body.target != 'question':
                review.update(review_required=False, current_item_id=None, resolution={
                    'outcome': body.outcome, 'reason': body.reason, 'resolved_by': staff['name'], 'at': d.timestamp(),
                })
                visit['phase'] = 'complete'
            elif visit['staff_question'] and body.target != 'teach-back':
                visit['staff_question'] = None
            else:
                raise conflict('There is no pending staff review for this visit.')
            visit['state_revision'] += 1
            store.save(db, visit)
            return public_visit(db, visit, settings, 'staff')

    @app.post('/api/staff/visits/{visit_id}/replace')
    def replace(visit_id: str, _staff=Depends(staff_access)):
        new_secret = token()
        with store.connect(write=True) as db:
            visit = active_visit(store, db, visit_id)
            db.execute('UPDATE invitations SET token_hash=?, expires_at=? WHERE id=?', (digest(new_secret), d.timestamp(days=90), visit_id))
            db.execute('DELETE FROM caregiver_grants WHERE visit_id=?', (visit_id,))
            visit['share'] = None
            visit['state_revision'] += 1
            visit.pop('speech_pending', None)
            store.save(db, visit)
            return {**public_visit(db, visit, settings, 'staff'), 'patient_token': new_secret, 'patient_url': f'/visit/{new_secret}'}

    @app.post('/api/patient/{secret}/share')
    def share_plan(secret: str, body: d.Share):
        with store.connect(write=True) as db:
            visit = patient_visit(store, db, secret)
            if body.action == 'revoke':
                db.execute('DELETE FROM caregiver_grants WHERE visit_id=?', (visit['id'],))
                visit['share'] = None
            else:
                if not visit['plan'] or d.status(visit) != 'complete':
                    raise conflict('Clinic staff must resolve any remaining review before sharing.')
                if visit['share'] and visit['share']['expires_at'] > d.timestamp():
                    return public_visit(db, visit, settings, 'patient', secret)
                db.execute('DELETE FROM caregiver_grants WHERE visit_id=?', (visit['id'],))
                grant = token()
                expiry = d.timestamp(days=7)
                db.execute('INSERT INTO caregiver_grants VALUES (?, ?, ?, ?)', (digest(grant), visit['id'], visit['plan']['version'], expiry))
                visit['share'] = {'url': f'/recap/{grant}', 'expires_at': expiry}
            store.save(db, visit)
            return public_visit(db, visit, settings, 'patient', secret)

    @app.post('/api/patient/{secret}/delete')
    def delete(secret: str, _body: d.Delete):
        with store.connect(write=True) as db:
            invitation, visit = patient_state(store, db, secret)
            if invitation['status'] == 'deleted':
                return {'status': 'deleted'}
            if not visit:
                raise missing()
            db.execute("UPDATE invitations SET status='deleted', id=?, reference=?, expires_at=? WHERE token_hash=?", (
                secrets.token_hex(12), 'deleted-' + secrets.token_hex(12), d.timestamp(hours=24), digest(secret),
            ))
            db.execute('DELETE FROM visits WHERE id=?', (visit['id'],))
            return {'status': 'deleted'}

    @app.post('/api/patient/{secret}/question')
    def question(secret: str, body: d.Question):
        with store.connect() as db:
            visit = patient_visit(store, db, secret)
            plan = visit['plan']
            if not plan:
                raise conflict('A clinician-confirmed plan is required.')
            check_version(body.version, plan['version'])
        answer_text, item = ai.answer_plan_question(plan, body.text, plan['language'], mode=speech_mode)
        can_request_staff = body.request_staff and body.context == 'clinic'
        with store.connect(write=can_request_staff) as db:
            visit = patient_visit(store, db, secret)
            check_version(plan['version'], visit['plan']['version'] if visit['plan'] else None)
            if item:
                patient_item = {key: value for key, value in item.items() if key != 'source'}
                return {'answer': answer_text, 'item': patient_item, 'staff_requested': False}
            requested = can_request_staff and visit['phase'] != 'complete'
            if requested:
                visit['staff_question'] = {'text': body.text, 'at': d.timestamp(), 'version': plan['version']}
                store.save(db, visit)
            return {'answer': answer_text, 'item': None, 'staff_requested': requested}

    def caregiver_visit(db, secret):
        grant = db.execute('SELECT * FROM caregiver_grants WHERE token_hash=? AND expires_at > ?', (digest(secret), d.timestamp())).fetchone()
        if not grant:
            raise missing()
        visit = store.visit(db, grant['visit_id'])
        if not visit or not visit['plan'] or visit['plan']['version'] != grant['version']:
            raise missing()
        return grant, visit

    @app.get('/api/recap/{secret}')
    @app.get('/api/caregiver/{secret}')
    def caregiver(secret: str):
        with store.connect() as db:
            grant, visit = caregiver_visit(db, secret)
            return {
                'status': 'shared', 'plan': plan_view(db, visit, f'/api/caregiver/{secret}', 'caregiver'),
                'expires_at': grant['expires_at'], 'simulated_speech': speech_mode == 'fixture',
            }

    def read_audio(db, visit, version, byte_range):
        if not visit['plan'] or visit['plan']['version'] != version:
            raise missing()
        row = db.execute("SELECT audio FROM audio_jobs WHERE visit_id=? AND version=? AND status='ready'", (visit['id'], version)).fetchone()
        if not row or not row['audio']:
            raise missing()
        return media(row['audio'], byte_range)

    @app.get('/api/patient/{secret}/audio/{version}')
    def patient_audio(secret: str, version: int, range: str | None = Header(default=None)):
        with store.connect() as db:
            return read_audio(db, patient_visit(store, db, secret), version, range)

    @app.get('/api/caregiver/{secret}/audio/{version}')
    def caregiver_audio(secret: str, version: int, range: str | None = Header(default=None)):
        with store.connect() as db:
            _, visit = caregiver_visit(db, secret)
            return read_audio(db, visit, version, range)

    @app.post('/api/patient/{secret}/audio/retry')
    def retry_audio(secret: str, body: d.Version | None = None):
        with store.connect(write=True) as db:
            visit = patient_visit(store, db, secret)
            plan = visit['plan']
            if not plan:
                raise conflict('A clinician-confirmed plan is required first.')
            check_version(body.version if body else None, plan['version'])
            if speech_mode != 'disabled':
                db.execute("UPDATE audio_jobs SET status='pending' WHERE visit_id=? AND version=? AND status='failed' AND attempts < ?", (
                    visit['id'], plan['version'], MAX_JOB_ATTEMPTS,
                ))
            return public_visit(db, visit, settings, 'patient', secret)

    @app.get('/api/patient/{secret}/prompt-audio')
    def prompt_audio(secret: str, language: d.Language | None = None):
        with store.connect() as db:
            invitation, visit = patient_state(store, db, secret)
            if not visit and invitation['status'] != 'invited':
                raise missing()
            if visit and d.status(visit) == 'urgent':
                language = language or visit['prompt_language']
                words = d.URGENT[d.LANGUAGES[language]]
            elif visit and d.status(visit) == 'intake':
                language = language or visit['prompt_language']
                words = d.PROMPTS[d.current_prompt(visit)['id']][d.LANGUAGES[language]]
            elif not visit:
                language = language or 'en'
                words = d.CONSENT[d.LANGUAGES[language]]
            else:
                raise missing()
        try:
            data = speech.synthesize(words, language)
        except SpeechUnavailable:
            raise Problem(503, 'audio-unavailable', 'Audio is temporarily unavailable.', 'Read the displayed text or try playback again.') from None
        with store.connect() as db:
            fresh, updated = patient_state(store, db, secret)
            if fresh['status'] != invitation['status'] or (visit and (not updated or updated['state_revision'] != visit['state_revision'])):
                raise conflict()
        return media(data, None)

    @app.get('/api/patient/{secret}/item-audio/{version}')
    def item_audio(secret: str, version: int, item_id: str):
        with store.connect() as db:
            visit = patient_visit(store, db, secret)
            plan = visit['plan']
            if not plan or plan['version'] != version:
                raise missing()
            item = next((item for item in plan['items'] if item['id'] == item_id), None)
            if not item:
                raise missing()
        try:
            data = speech.synthesize(item['text'], plan['language'])
        except SpeechUnavailable:
            raise Problem(503, 'audio-unavailable', 'Audio is temporarily unavailable.', 'Read the confirmed instruction or retry playback.') from None
        with store.connect() as db:
            current = patient_visit(store, db, secret)
            if not current['plan'] or current['plan']['version'] != version:
                raise missing()
        return media(data, None)

    def speech_reference(secret, purpose, language, prompt, version):
        with store.connect() as db:
            invitation, visit = patient_state(store, db, secret)
            reference = {'language': language or (visit['language'] if visit else 'en'), 'purpose': purpose, 'prompt': '', 'text': ''}
            if purpose == 'consent':
                if invitation['status'] != 'invited':
                    raise conflict('This invitation has already been resolved.')
            elif not visit:
                raise conflict('Accept the consent prompt before recording an answer.')
            elif purpose == 'intake':
                active = d.current_prompt(visit)
                if d.status(visit) != 'intake' or not active or (prompt and prompt != active['id']):
                    raise conflict()
                reference['prompt'] = active['id']
            else:
                review = visit['teach_back']
                plan = visit['plan']
                if not plan or visit['phase'] != 'teach_back' or review['review_required']:
                    raise conflict()
                check_version(version, plan['version'])
                item = next(item for item in plan['items'] if item['id'] == review['current_item_id'])
                if prompt and prompt != item['id']:
                    raise conflict()
                reference['text'] = item['text']
        if speech_mode == 'disabled':
            raise Problem(503, 'speech-disabled', 'Recording is unavailable in this environment.', 'Type your answer or use the consent buttons.')
        return invitation, visit, reference

    async def process_capture(secret, capture, media_type, scenario, reference, invitation, visit, streaming_result=None):
        purpose = reference['purpose']
        if len(capture) > MAX_CAPTURE_BYTES:
            raise Problem(413, 'capture-too-large', 'The recording exceeds the upload limit.', 'Record a shorter answer or type it.')
        if capture and speech_mode != 'fixture' and (media_type not in SUPPORTED_AUDIO or not valid_audio_header(capture, media_type)):
            raise Problem(422, 'invalid-capture', 'The recording format is invalid or unsupported.', 'Try the microphone again or type your answer.')
        if (not capture and speech_mode != 'fixture') or scenario == 'empty' and speech_mode == 'fixture':
            return {'captured': False, 'text': '', 'transcript': '', 'source': None, 'language': None}
        failure = None
        provider = getattr(speech, 'active_stt_provider', speech_mode)
        verbatim = False
        try:
            if streaming_result is not None:
                transcript, detected, provider, verbatim = streaming_result
            elif adapter is None:
                transcript, detected, provider, verbatim = await run_in_threadpool(
                    speech.transcribe_with_source, capture, media_type, scenario, reference,
                )
            else:
                transcript, detected = await run_in_threadpool(speech.transcribe, capture, media_type, scenario, reference)
        except SpeechUnavailable as exc:
            transcript, detected = '', None
            failure = 'provider-timeout' if isinstance(exc, SpeechTimeout) else 'provider-unavailable'
        with store.connect(write=purpose != 'consent') as db:
            fresh, updated = patient_state(store, db, secret)
            if fresh['status'] != invitation['status'] or (visit and (not updated or updated['state_revision'] != visit['state_revision'])):
                raise conflict()
            if purpose == 'consent':
                answer = d.normalized(transcript)
                if answer in {'yes', 'i agree', 'हाँ', 'हां', 'मैं सहमत हूँ', 'అవును', 'నేను అంగీకరిస్తున్నాను'}:
                    action = 'accept'
                elif answer in {'no', 'i decline', 'नहीं', 'मैं असहमत हूँ', 'లేదు', 'నేను అంగీకరించను'}:
                    action = 'decline'
                else:
                    action = None
                message = f"{secret}:{action}:{reference['language']}".encode()
                operation_id = hmac.digest(voice_proof, message, 'sha256').hex() if action else None
                return {'captured': True, 'text': '', 'transcript': '', 'source': None, 'language': detected, 'consent_action': action, 'operation_id': operation_id, 'speech_id': operation_id, 'issue': failure}
            if not transcript or (purpose == 'intake' and d.urgent_match(transcript)):
                if purpose == 'intake':
                    reason = 'Patient-reported concern requires immediate nurse review.' if transcript else 'A recording was captured without a reliable transcript.'
                    set_urgent(updated, reason, transcript, detected)
                else:
                    updated['teach_back']['review_required'] = True
                updated['state_revision'] += 1
                store.save(db, updated)
                return {
                    'captured': True, 'text': transcript, 'transcript': transcript, 'source': 'Speech service transcript',
                    'language': detected, 'issue': failure or ('unusable-transcription' if not transcript else None),
                    'visit': public_visit(db, updated, settings, 'patient', secret),
                }
            speech_id = token()
            updated['state_revision'] += 1
            updated['speech_pending'] = {
                'id': speech_id, 'purpose': purpose, 'revision': updated['state_revision'],
                'transcript': transcript, 'language': detected, 'provider': provider, 'verbatim': verbatim,
            }
            store.save(db, updated)
            source_label = 'verbatim' if verbatim else 'Speech service transcript'
            return {'captured': True, 'text': transcript, 'transcript': transcript, 'source': source_label, 'language': detected, 'speech_id': speech_id, 'provider': provider}

    @app.post('/api/patient/{secret}/speech')
    async def transcribe(
        secret: str, audio: UploadFile | None = File(default=None),
        scenario: str | None = Form(default=None, max_length=40), language: d.Language | None = Form(default=None),
        purpose: Literal['intake', 'consent', 'teach-back'] = Form(default='intake'),
        prompt: str | None = Form(default=None, max_length=300), version: int | None = Form(default=None),
    ):
        invitation, visit, reference = speech_reference(secret, purpose, language, prompt, version)
        capture = await audio.read(MAX_CAPTURE_BYTES + 1) if audio else b''
        media_type = (audio.content_type or '').split(';')[0].lower() if audio else ''
        return await process_capture(secret, capture, media_type, scenario, reference, invitation, visit)

    class StreamStart(BaseModel):
        type: Literal['start']
        language: d.Language | None = None
        purpose: Literal['intake', 'consent', 'teach-back'] = 'intake'
        prompt: str | None = Field(default=None, max_length=300)
        version: int | None = None
        scenario: str | None = Field(default=None, max_length=40)
        mime_type: str = Field(default='audio/webm', max_length=200)

    class StreamStop(BaseModel):
        type: Literal['stop']

    @app.websocket('/api/patient/{secret}/speech/stream')
    async def transcribe_stream(websocket: WebSocket, secret: str):
        await websocket.accept()
        stream = None
        try:
            async with asyncio.timeout(40):
                first = await websocket.receive()
                if first['type'] == 'websocket.disconnect':
                    return
                config = StreamStart.model_validate_json(first.get('text') or '')
                invitation, visit, reference = speech_reference(
                    secret, config.purpose, config.language, config.prompt, config.version,
                )
                media_type = config.mime_type.split(';')[0].lower()
                incoming = asyncio.Queue()

                async def send_partial(text, detected):
                    if config.purpose != 'consent' and text:
                        await websocket.send_json({'type': 'partial', 'text': text, 'language': detected})

                chunks = bytearray()
                while True:
                    message = await websocket.receive()
                    if message['type'] == 'websocket.disconnect':
                        return
                    if message.get('bytes') is not None:
                        if len(chunks) + len(message['bytes']) > MAX_CAPTURE_BYTES:
                            raise Problem(413, 'capture-too-large', 'The recording exceeds the upload limit.', 'Record a shorter answer or type it.')
                        chunk = message['bytes']
                        if not chunk:
                            continue
                        first_chunk = not chunks
                        chunks.extend(chunk)
                        if (first_chunk and speech_mode == 'real' and getattr(speech, 'active_stt_provider', None) == 'wispr'
                                and media_type in SUPPORTED_AUDIO and hasattr(speech, 'stream_wispr')):
                            stream = asyncio.create_task(speech.stream_wispr(media_type, reference, incoming, send_partial))
                        if stream and not stream.done():
                            incoming.put_nowait(chunk)
                        progress = {'type': 'partial', 'bytes_received': len(chunks)}
                        if first_chunk and speech_mode == 'fixture' and config.purpose != 'consent':
                            try:
                                text, detected = Speech.fixture_transcript(config.scenario, reference)
                                if text:
                                    progress.update(text=text, language=detected)
                            except SpeechUnavailable:
                                pass
                        await websocket.send_json(progress)
                    else:
                        StreamStop.model_validate_json(message.get('text') or '')
                        break
                streaming_result = None
                if stream:
                    incoming.put_nowait(None)
                    try:
                        streaming_result = await asyncio.wait_for(stream, timeout=4)
                    except (SpeechUnavailable, TimeoutError):
                        # The buffered audio still goes through header validation and REST.
                        pass
                result = await process_capture(
                    secret, bytes(chunks), media_type, config.scenario, reference, invitation, visit, streaming_result,
                )
            transport = 'provider-stream' if streaming_result is not None else 'buffered'
            await websocket.send_json({'type': 'final', 'transport': transport, **result})
        except WebSocketDisconnect:
            return
        except Problem as problem:
            await websocket.send_json({**problem.payload, 'type': 'error'})
        except (ValidationError, TimeoutError):
            await websocket.send_json({'type': 'error', 'detail': 'The recording could not be completed.'})
        finally:
            if stream:
                stream.cancel()
                await asyncio.gather(stream, return_exceptions=True)
        await websocket.close()

    default_static = Path(__file__).resolve().parents[2] / 'web' / 'dist'
    static = Path(os.getenv('VISITECHO_STATIC_DIR', str(default_static))).resolve()
    if (static / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=static / 'assets'), name='assets')

    @app.get('/{path:path}', include_in_schema=False)
    def frontend(path: str):
        if path.startswith('api/') or not (static / 'index.html').is_file():
            raise missing()
        file = (static / path).resolve()
        if static in file.parents and file.is_file():
            return FileResponse(file)
        return FileResponse(static / 'index.html')

    return app


app = create_app()
