import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..core.domain import priority, timestamp


def token():
    return secrets.token_urlsafe(32)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Store:
    def __init__(self, filename):
        self.filename = Path(filename)

    def initialize(self):
        self.filename.parent.mkdir(parents=True, exist_ok=True)
        with self.connect(transaction=False) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS invitations (
                    token_hash TEXT PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    reference TEXT UNIQUE NOT NULL, expires_at TEXT NOT NULL,
                    status TEXT NOT NULL, assisted INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS visits (
                    id TEXT PRIMARY KEY, priority INTEGER NOT NULL,
                    priority_at TEXT NOT NULL, content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS visits_queue ON visits(priority, priority_at, id);
                CREATE TABLE IF NOT EXISTS staff_sessions (
                    token_hash TEXT PRIMARY KEY, role TEXT NOT NULL, expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS caregiver_grants (
                    token_hash TEXT PRIMARY KEY, visit_id TEXT UNIQUE NOT NULL,
                    version INTEGER NOT NULL, expires_at TEXT NOT NULL,
                    FOREIGN KEY (visit_id) REFERENCES visits(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS audio_jobs (
                    visit_id TEXT NOT NULL, version INTEGER NOT NULL, language TEXT NOT NULL,
                    status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    lease_until TEXT, audio BLOB,
                    PRIMARY KEY (visit_id, version),
                    FOREIGN KEY (visit_id) REFERENCES visits(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS pending_audio ON audio_jobs(status, lease_until);
            ''')
            if 'assisted' not in {column['name'] for column in db.execute('PRAGMA table_info(invitations)')}:
                db.execute('ALTER TABLE invitations ADD COLUMN assisted INTEGER NOT NULL DEFAULT 0')

    @contextmanager
    def connect(self, write=False, transaction=True):
        db = sqlite3.connect(self.filename, timeout=2, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA secure_delete=ON')
        try:
            with db:
                if transaction:
                    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield db
        finally:
            db.close()

    @staticmethod
    def visit(db, visit_id):
        row = db.execute('SELECT content FROM visits WHERE id = ?', (visit_id,)).fetchone()
        return json.loads(row['content']) if row else None

    @staticmethod
    def save(db, visit):
        time = timestamp()
        rank = priority(visit)
        previous = db.execute('SELECT priority FROM visits WHERE id = ?', (visit['id'],)).fetchone()
        if previous and previous['priority'] != rank:
            visit['priority_at'] = time
        visit['updated_at'] = time
        db.execute('''
            INSERT INTO visits VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET priority=excluded.priority,
            priority_at=excluded.priority_at, content=excluded.content
        ''', (visit['id'], rank, visit['priority_at'], json.dumps(visit, ensure_ascii=False)))

    @staticmethod
    def invitation(db, secret):
        return db.execute('SELECT * FROM invitations WHERE token_hash = ?', (digest(secret),)).fetchone()

    @staticmethod
    def audio_job(db, visit):
        return db.execute('SELECT status FROM audio_jobs WHERE visit_id=? AND version=?', (
            visit['id'], visit['plan']['version'],
        )).fetchone()
