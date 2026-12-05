"""Focused integration tests with explicit simulated model and isolated product database."""
import asyncio
import json
import sqlite3
import time

import httpx
import pytest
from pydantic_ai.models.test import TestModel
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse

from api import create_app
from engine import recommend
from main import ROOT, create_agent

OUTPUT = {'answer': 'Coorg matches coffee and quiet stays.', 'recommendations': [
    {'destination_id': 'dest_coorg', 'reason': 'Coffee estates and quiet cottages.', 'peer_trip_ids': ['trip_002']}]}

@pytest.fixture
def db(tmp_path):
    path = tmp_path / 'product.sqlite'
    # SQLite backup includes committed WAL data; each test owns an isolated copy.
    with sqlite3.connect(ROOT / 'data/data.sqlite') as source, sqlite3.connect(path) as target:
        source.backup(target)
        for table in ('turn_events', 'turns', 'conversations'):
            if target.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                target.execute(f'DELETE FROM {table}')
    return path

def client(app, token='one'):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test',
                             headers={'Authorization': f'Bearer {token}'})

async def settled(c, id):
    for _ in range(100):
        value = (await c.get(f'/v1/conversations/{id}')).json()
        if value['turns'] and value['turns'][-1]['state'] != 'running':
            return value
        await asyncio.sleep(.01)
    raise AssertionError('Turn did not settle')

async def test_api_shared_database_reload_followup_and_idempotency(db):
    model = TestModel(custom_output_args=OUTPUT)
    first = create_app(db_path=db, token='one', session_id='runtime-one', model=model)
    second = create_app(db_path=db, token='two', session_id='runtime-two', model=TestModel(custom_output_args={'answer':'Compare the saved ideas.', 'recommendations':[]}))
    async with client(first) as a, client(second, 'two') as b:
        assert (await a.get('/v1/profiles')).status_code == 200
        conv = (await a.post('/v1/conversations', json={'person_id': 'person_001'})).json()
        id = conv['id']
        body = {'request_id': 'same', 'message': 'Nature and coffee please'}
        one = (await a.post(f'/v1/conversations/{id}/turns', json=body)).json()
        two = (await b.post(f'/v1/conversations/{id}/turns', json=body)).json()
        assert one['id'] == two['id']
        result = await settled(a, id)
        assert result == (await b.get(f'/v1/conversations/{id}')).json()
        card = result['turns'][0]['result']['recommendations'][0]
        assert card['name'] == 'Coorg'
        assert card['peer_trips'][0]['feedback'] == 'Coffee estates and a quiet cottage matched my interests perfectly.'
        assert 'history_json' not in result['turns'][0]
        assert (await a.post(f'/v1/conversations/{id}/turns', json={**body, 'message': 'Different'})).status_code == 409
        assert (await b.post(f'/v1/conversations/{id}/turns', json={'request_id': 'follow', 'message': 'Compare with Pokhara'})).status_code == 202
        await settled(b, id)
        restarted = create_app(db_path=db, token='three', model=model)
        async with client(restarted, 'three') as c:
            saved = (await c.get(f'/v1/conversations/{id}')).json()
            assert len(saved['turns']) == 2
            assert all(t['state'] == 'completed' for t in saved['turns'])
        with first.state.store.connect() as connection:
            history = json.loads(connection.execute('SELECT history_json FROM turns ORDER BY created_at DESC LIMIT 1').fetchone()[0])
            assert any('Nature and coffee' in str(message) for message in history)
            assert connection.execute("SELECT COUNT(*) FROM turn_events WHERE kind='completed'").fetchone()[0] == 2

async def test_auth_input_and_unknown_entities(db):
    app = create_app(db_path=db, token='one', model=TestModel(custom_output_args=OUTPUT))
    async with client(app, 'wrong') as c:
        assert (await c.get('/v1/profiles')).status_code == 401
    async with client(app) as c:
        assert (await c.post('/v1/conversations', json={'person_id': 'missing'})).status_code == 404
        assert (await c.get('/v1/conversations/missing')).status_code == 404
        assert (await c.post('/v1/conversations/missing/turns', json={'request_id': 'id', 'message': ' '})).status_code == 422
        assert (await c.post('/v1/conversations', json={'person_id': 'person_001', 'model': 'other'})).status_code == 422

@pytest.mark.parametrize('output', [
    {**OUTPUT, 'recommendations': [{'destination_id': 'invented', 'reason': 'fake', 'peer_trip_ids': []}]},
    {**OUTPUT, 'recommendations': [{'destination_id': 'dest_coorg', 'reason': 'fake', 'peer_trip_ids': ['trip_010']}]},
    {**OUTPUT, 'recommendations': [{'destination_id': 'dest_coorg', 'reason': 'fake', 'peer_trip_ids': ['trip_001']}]},
])
async def test_invalid_or_negative_peer_evidence_fails_without_fallback(db, output):
    app = create_app(db_path=db, token='one', model=TestModel(custom_output_args=output))
    async with client(app) as c:
        id = (await c.post('/v1/conversations', json={'person_id': 'person_001'})).json()['id']
        await c.post(f'/v1/conversations/{id}/turns', json={'request_id': 'bad', 'message': 'Recommend'})
        turn = (await settled(c, id))['turns'][0]
        assert turn['state'] == 'failed' and turn['result'] is None
        assert turn['error']['code'] == 'model_failed'

async def test_provider_failure_and_expired_run(db):
    async def unavailable(messages, info):
        raise RuntimeError('secret provider message must not escape')
    app = create_app(db_path=db, token='one', model=FunctionModel(unavailable))
    async with client(app) as c:
        id = (await c.post('/v1/conversations', json={'person_id': 'person_001'})).json()['id']
        await c.post(f'/v1/conversations/{id}/turns', json={'request_id': 'fail', 'message': 'Recommend'})
        turn = (await settled(c, id))['turns'][0]
        assert turn['state'] == 'failed' and turn['result'] is None
        assert 'secret' not in json.dumps(turn)
        from engine import manifest
        old, _, _, _ = app.state.store.claim(id, 'interrupted', 'Again', manifest('test'))
        with app.state.store.connect() as con:
            con.execute('UPDATE turns SET deadline=? WHERE id=?', (time.time()-1, old['id']))
        saved = (await c.get(f'/v1/conversations/{id}')).json()
        assert saved['turns'][-1]['error']['code'] == 'interrupted'
        app.state.store.finish(old['id'], result={'answer':'late','tools':[],'usage':{}}, history='[]')
        assert app.state.store.conversation(id)['turns'][-1]['state'] == 'failed'

async def test_timeout_and_concurrent_turn_rejected(db):
    async def slow(messages, info):
        await asyncio.sleep(1)
        return ModelResponse(parts=[])
    app = create_app(db_path=db, token='one', model=FunctionModel(slow), timeout=.05)
    async with client(app) as c:
        id = (await c.post('/v1/conversations', json={'person_id': 'person_001'})).json()['id']
        await c.post(f'/v1/conversations/{id}/turns', json={'request_id': 'first', 'message': 'Recommend'})
        assert (await c.post(f'/v1/conversations/{id}/turns', json={'request_id': 'second', 'message': 'Again'})).status_code == 409
        assert (await settled(c, id))['turns'][0]['error']['code'] == 'timeout'

async def test_peer_tools_all_profiles_and_no_overlap(db):
    for index in range(1,9):
        id = f'person_{index:03}'
        a = create_agent(id, TestModel(), db_path=db, quiet=True)
        peers = a._function_toolset.tools['get_similar_travelers_trips'].function()
        assert all(p['traveler_id'] != id and p['rating'] >= 4 and p['shared_interests'] for p in peers)
    with create_app(db_path=db, token='one').state.store.connect() as con:
        con.execute("UPDATE people SET interests='astronomy' WHERE id='person_001'")
    output = {**OUTPUT, 'recommendations': [{'destination_id':'dest_coorg','reason':'Catalog idea','peer_trip_ids':[]}]}
    result, _ = await recommend('person_001','Ideas','[]',db,model=TestModel(custom_output_args=output))
    assert result['recommendations'][0]['peer_trips'] == []
