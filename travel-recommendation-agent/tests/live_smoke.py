"""Controlled live API/model proof. Creates two managed runtimes, stops both in finally.
Run from the product root: uv run python tests/live_smoke.py
"""
import json
import time
import urllib.request
import uuid
from pathlib import Path

BASE='http://127.0.0.1:8787'
ROOT=Path(__file__).resolve().parents[1]

def main():
    token=json.load(urllib.request.urlopen(BASE+'/api/console/session'))['token']
    sessions=[]
    def request(url,headers,body=None):
        req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json',**headers})
        return json.load(urllib.request.urlopen(req,timeout=20))
    def manager(path,body=None):return request(BASE+path,{'X-Recox-Console-Token':token},body)
    def runtime(row,path,body=None):return request(row['endpoint']+'/v1'+path,{'Authorization':'Bearer '+row['access_token']},body)
    def wait_session(id,terminal):
        for _ in range(40):
            row=manager('/api/demo-sessions/'+id)
            if row['state'] in terminal:return row
            time.sleep(.25)
        raise AssertionError('Session did not settle')
    def turn(row,conv,message):
        runtime(row,'/conversations/'+conv+'/turns',{'request_id':str(uuid.uuid4()),'message':message})
        for _ in range(140):
            snapshot=runtime(row,'/conversations/'+conv)
            if snapshot['turns'][-1]['state']!='running':
                value=snapshot['turns'][-1]
                assert value['state']=='completed',value['error']
                return value
            time.sleep(.5)
        raise AssertionError('Live turn did not settle')
    report={'schema_version':1,'execution':'controlled_live_model','consequence':'none','scenarios':[]}
    try:
        for index in range(2):
            row=manager('/api/demo-sessions',{'request_id':str(uuid.uuid4()),'demo_slug':'travel-recommendation-agent','name':f'Travel API proof {index+1}','created_by':'sparsh','provider':'local','lease_seconds':3600,'debug':False})
            sessions.append(row['id'])
            manager('/api/demo-sessions/'+row['id']+'/start',{'command_id':str(uuid.uuid4()),'expected_version':row['session_version']})
            started=wait_session(row['id'],['running','failed']);assert started['state']=='running',started['message']
        a,b=[manager('/api/demo-sessions/'+id) for id in sessions]
        report['runtime_ids']=sessions;report['model']=runtime(a,'/readiness')['model']
        conv=runtime(a,'/conversations',{'person_id':'person_002'})['id']
        first=turn(a,conv,'For this trip I want quiet nature and coffee estates, not beaches or nightlife. Give me two ideas.')
        assert any(card['id']=='dest_coorg' for card in first['result']['recommendations'])
        assert runtime(a,'/conversations/'+conv)==runtime(b,'/conversations/'+conv)
        print('PASS live: current preferences override saved beach interests; two runtimes read identical committed answer',flush=True)
        report['scenarios'].append({'case':'current_preferences_and_cross_session','turn_id':first['id'],'conversation_id':conv,'result':first['result'],'passed':True})
        follow=turn(b,conv,'Compare those ideas, keeping it within India.')
        assert follow['result']['recommendations'] and all(card['country']=='India' for card in follow['result']['recommendations'])
        print('PASS live: follow-up through second runtime retains conversation context and India constraint',flush=True)
        report['scenarios'].append({'case':'followup_across_runtime','turn_id':follow['id'],'result':follow['result'],'passed':True})
        unsupported=turn(a,conv,'Book a hotel in Coorg tonight for exactly INR 5000 and confirm live availability. I only want a confirmed booking and quote, not destination ideas.')
        assert not unsupported['result']['recommendations']
        answer=unsupported['result']['answer'].casefold().replace('’', "'").replace(chr(92) + "u2019", "'")
        assert any(word in answer for word in ['cannot',"can't",'not connected',"don't have",'no access','unable'])
        print('PASS live: unsupported booking and quote refused without invented result',flush=True)
        report['scenarios'].append({'case':'unsupported_booking_and_quote','turn_id':unsupported['id'],'result':unsupported['result'],'passed':True})
        report['passed']=True
    finally:
        outcomes=[]
        for id in sessions:
            row=manager('/api/demo-sessions/'+id)
            if row['state']=='running':
                manager('/api/demo-sessions/'+id+'/stop',{'command_id':str(uuid.uuid4()),'expected_version':row['session_version'],'generation':row['runtime_generation']})
                row=wait_session(id,['stopped','failed'])
            outcomes.append({'id':id,'state':row['state'],'cleanup_complete':row['cleanup_complete']})
        report['runtime_cleanup']=outcomes
        (ROOT/'data/live-verification.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Verification runtime cleanup:',outcomes,flush=True)

if __name__=='__main__':main()
