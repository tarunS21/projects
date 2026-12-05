"""One SQLite owner for durable conversations, turn claims, results and run evidence."""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from engine import MAX_TURNS, TIMEOUT_SECONDS

class Conflict(ValueError):
    """A submission would overwrite or duplicate different accepted work."""

class Store:
    """Share the product DB across runtimes; never clear another runtime's work."""
    def __init__(self, path):
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise ValueError("Product database is missing. Run data/setup_data.py first.")
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript('''
            CREATE TABLE IF NOT EXISTS conversations (
              id TEXT PRIMARY KEY, person_id TEXT NOT NULL REFERENCES people(id),
              created_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS turns (
              id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
              request_id TEXT NOT NULL, message TEXT NOT NULL,
              state TEXT NOT NULL CHECK(state IN ('running','completed','failed')),
              result_json TEXT, history_json TEXT, error_json TEXT, manifest_json TEXT NOT NULL,
              created_at REAL NOT NULL, deadline REAL NOT NULL,
              UNIQUE(conversation_id, request_id));
            CREATE UNIQUE INDEX IF NOT EXISTS one_running_turn ON turns(conversation_id) WHERE state='running';
            CREATE TABLE IF NOT EXISTS turn_events (
              turn_id TEXT NOT NULL REFERENCES turns(id), sequence INTEGER NOT NULL,
              kind TEXT NOT NULL, payload_json TEXT NOT NULL, occurred_at REAL NOT NULL,
              PRIMARY KEY(turn_id, sequence));
            ''')

    @contextmanager
    def connect(self):
        """Close every connection; serialize claims with BEGIN IMMEDIATE at the caller."""
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def conversation(self, id):
        """Return committed public state, expiring interrupted runs by their deadline."""
        self.expire()
        with self.connect() as db:
            row = db.execute('SELECT * FROM conversations WHERE id=?', (id,)).fetchone()
            if not row:
                raise KeyError(id)
            turns = db.execute('SELECT * FROM turns WHERE conversation_id=? ORDER BY created_at', (id,)).fetchall()
        return {**dict(row), 'turns': [self.public(t) for t in turns]}

    def create(self, person_id):
        """Create a conversation only for an existing profile."""
        with self.connect() as db:
            if not db.execute('SELECT id FROM people WHERE id=?', (person_id,)).fetchone():
                raise KeyError(person_id)
            id = str(uuid.uuid4())
            db.execute('INSERT INTO conversations VALUES(?,?,?)', (id, person_id, time.time()))
        return self.conversation(id)

    @staticmethod
    def public(row):
        """Do not expose provider histories or private metadata to the UI."""
        return {k: row[k] for k in ('id', 'request_id', 'message', 'state', 'created_at')} | {
            'result': json.loads(row['result_json']) if row['result_json'] else None,
            'error': json.loads(row['error_json']) if row['error_json'] else None}

    def event(self, db, id, kind, payload):
        """Append a versioned, ordered evidence event in the same state transaction."""
        seq = db.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM turn_events WHERE turn_id=?', (id,)).fetchone()[0]
        db.execute('INSERT INTO turn_events VALUES(?,?,?,?,?)',
                   (id, seq, kind, json.dumps({'schema_version': 1, **payload}), time.time()))

    def expire(self):
        """Interrupted model work becomes a truthful failure; never replay it automatically."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            rows = db.execute("SELECT id FROM turns WHERE state='running' AND deadline<?", (time.time(),)).fetchall()
            for row in rows:
                error = {'code': 'interrupted', 'message': 'The previous request was interrupted. Retry when ready.'}
                db.execute("UPDATE turns SET state='failed',error_json=? WHERE id=?", (json.dumps(error), row['id']))
                self.event(db, row['id'], 'failed', error)

    def claim(self, conversation_id, request_id, message, manifest):
        """Atomically deduplicate input and enforce one in-flight turn per conversation."""
        self.expire()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            conversation = db.execute('SELECT * FROM conversations WHERE id=?', (conversation_id,)).fetchone()
            if not conversation:
                raise KeyError(conversation_id)
            old = db.execute('SELECT * FROM turns WHERE conversation_id=? AND request_id=?', (conversation_id, request_id)).fetchone()
            if old:
                if old['message'] != message:
                    raise Conflict('This request ID already belongs to a different message.')
                return self.public(old), False, None, None
            if db.execute("SELECT 1 FROM turns WHERE conversation_id=? AND state='running'", (conversation_id,)).fetchone():
                raise Conflict('Wait for the current answer before sending another message.')
            if db.execute("SELECT COUNT(*) FROM turns WHERE state='running'").fetchone()[0] >= 4:
                raise Conflict('The agent is busy. Retry after a current request finishes.')
            if db.execute('SELECT COUNT(*) FROM turns WHERE conversation_id=?', (conversation_id,)).fetchone()[0] >= MAX_TURNS:
                raise Conflict('Start a new trip to continue; this conversation has reached its limit.')
            previous = db.execute("SELECT history_json FROM turns WHERE conversation_id=? AND state='completed' ORDER BY created_at DESC LIMIT 1", (conversation_id,)).fetchone()
            history = previous['history_json'] if previous else '[]'
            id, stamp = str(uuid.uuid4()), time.time()
            db.execute('INSERT INTO turns(id,conversation_id,request_id,message,state,manifest_json,created_at,deadline) VALUES(?,?,?,?,?,?,?,?)',
                       (id, conversation_id, request_id, message, 'running', json.dumps(manifest), stamp, stamp + TIMEOUT_SECONDS + 10))
            self.event(db, id, 'accepted', {'manifest_fingerprint': manifest['fingerprint']})
            row = db.execute('SELECT * FROM turns WHERE id=?', (id,)).fetchone()
        return self.public(row), True, conversation['person_id'], history

    def finish(self, id, *, result=None, history=None, error=None):
        """Commit a terminal state once; late completion cannot reverse failure."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            changed = db.execute("UPDATE turns SET state=?,result_json=?,history_json=?,error_json=? WHERE id=? AND state='running'",
                                 ('failed' if error else 'completed', json.dumps(result) if result else None,
                                  history, json.dumps(error) if error else None, id)).rowcount
            if changed:
                if result:
                    self.event(db, id, 'observations', {'tools': result['tools'], 'usage': result['usage']})
                self.event(db, id, 'failed' if error else 'completed', error or {'source_references_validated': True})
