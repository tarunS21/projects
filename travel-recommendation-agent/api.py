"""Authenticated managed-demo API; browser state is a projection of committed turns."""
import asyncio
import hmac
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from engine import TIMEOUT_SECONDS, configured_model, manifest, recommend
from main import ROOT, read
from store import Conflict, Store

class ConversationInput(BaseModel):
    """Demo profile selection is restricted to the existing synthetic directory."""
    model_config = ConfigDict(extra='forbid')
    person_id: str = Field(min_length=1, max_length=80)

class MessageInput(BaseModel):
    """Stable request ID makes uncertain transport retries safe."""
    model_config = ConfigDict(extra='forbid')
    request_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=4000)

    @field_validator('message', 'request_id')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Must not be blank.')
        return value.strip()

def create_app(*, db_path=None, token=None, session_id=None, model=None, timeout=TIMEOUT_SECONDS):
    """Tests may inject a model; runtime defaults never substitute simulated responses."""
    store = Store(db_path or os.getenv('TRAVEL_DB_PATH') or ROOT / 'data/data.sqlite')
    secret = token if token is not None else os.getenv('TRAVEL_SESSION_TOKEN', '')
    tasks = set()

    @asynccontextmanager
    async def lifespan(app):
        yield
        for task in list(tasks):
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title='Travel Recommendation Agent', lifespan=lifespan)
    app.state.store = store
    app.add_middleware(CORSMiddleware, allow_origin_regex=r'https?://(?:localhost|127\.0\.0\.1)(?::\d+)?',
                       allow_methods=['GET', 'POST', 'OPTIONS'], allow_headers=['Authorization', 'Content-Type'])

    @app.middleware('http')
    async def authorize(request: Request, call_next):
        if request.url.path not in ('/health', '/v1/capabilities') and request.method != 'OPTIONS':
            supplied = request.headers.get('authorization', '').removeprefix('Bearer ')
            if not secret:
                return JSONResponse(status_code=503, content={'detail': 'Runtime token is not configured.'})
            if not hmac.compare_digest(secret, supplied):
                return JSONResponse(status_code=401, content={'detail': 'Authentication required.'})
        return await call_next(request)

    @app.get('/health')
    def health():
        return {'status': 'ok', 'session_id': session_id or os.getenv('TRAVEL_SESSION_ID'),
                'runtime_generation': os.getenv('TRAVEL_RUNTIME_GENERATION'), 'runtime': 'local'}

    @app.get('/v1/capabilities')
    def capabilities():
        return {**health(), 'capabilities': ['travel-discovery', 'peer-evidence', 'shared-conversations'],
                'authentication': 'bearer', 'api_prefix': '/v1'}

    @app.get('/v1/readiness')
    def readiness():
        try:
            selected = model if model is not None else configured_model()
        except ValueError as exc:
            raise HTTPException(503, str(exc))
        return {'status': 'ready', 'model': selected.model_name, 'database': 'shared-product'}

    @app.get('/v1/profiles')
    def profiles():
        return {'profiles': read('SELECT * FROM people ORDER BY id', db_path=store.path)}

    @app.get('/v1/conversations')
    def conversations():
        store.expire()
        with store.connect() as db:
            rows = db.execute('SELECT * FROM conversations ORDER BY created_at DESC LIMIT 100').fetchall()
        return {'conversations': [dict(row) for row in rows]}

    @app.post('/v1/conversations', status_code=201)
    def create(body: ConversationInput):
        try:
            return store.create(body.person_id)
        except KeyError:
            raise HTTPException(404, 'Profile not found.')

    @app.get('/v1/conversations/{id}')
    def snapshot(id: str):
        try:
            return store.conversation(id)
        except KeyError:
            raise HTTPException(404, 'Conversation not found.')

    async def execute(id, person_id, message, history, selected):
        try:
            async with asyncio.timeout(timeout):
                result, history_json = await recommend(person_id, message, history, store.path, model=selected)
            store.finish(id, result=result, history=history_json)
        except asyncio.CancelledError:
            store.finish(id, error={'code': 'interrupted', 'message': 'The runtime stopped. Retry this request when ready.'})
            raise
        except TimeoutError:
            store.finish(id, error={'code': 'timeout', 'message': 'The request took too long. Retry when ready.'})
        except Exception:
            store.finish(id, error={'code': 'model_failed', 'message': 'The agent could not produce a verified answer. Check model availability and retry.'})

    @app.post('/v1/conversations/{id}/turns', status_code=202)
    async def submit(id: str, body: MessageInput):
        # Resolve configuration before accepting work, without reserving a provider call.
        try:
            selected = model if model is not None else configured_model()
        except ValueError as exc:
            raise HTTPException(503, str(exc))
        try:
            turn, accepted, person_id, history = store.claim(id, body.request_id, body.message, manifest(selected.model_name))
        except KeyError:
            raise HTTPException(404, 'Conversation not found.')
        except Conflict as exc:
            raise HTTPException(409, str(exc))
        if accepted:
            task = asyncio.create_task(execute(turn['id'], person_id, body.message, history, selected))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
        return turn

    return app
