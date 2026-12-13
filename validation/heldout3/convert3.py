# ruff: noqa  (validation record: kept as run, not linted)
import json, glob
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout3'); R=H/'runs'; R.mkdir(exist_ok=True)
man=json.load(open(H/'manifest.json'))
cache={}
out=[]
for m in man:
    f=m['file']
    if f not in cache: cache[f]={(s['task_id'],s['trial']):s for s in json.load(open(H/'src'/f))['simulations']}
    s=cache[f][(m['task_id'],m['trial'])]
    model=f.split('_telecom')[0]
    ok=(s['reward_info'] or {}).get('reward',0)>=1
    import hashlib; name=f"tau2-{model.split('-2025')[0]}-telecom-{hashlib.sha1(s['task_id'].encode()).hexdigest()[:8]}-t{s['trial']}"
    tr=[]
    for x in s['messages']:
        c=x.get('content') or ''
        if x['role']=='user': tr.append({'role':'human','content':c})
        elif x['role']=='assistant':
            e={'role':'ai','content':c}
            if x.get('tool_calls'): e['tool_calls']=[{'id':t['id'],'name':t['name'],'args':t.get('arguments') or {}} for t in x['tool_calls'] if t.get('requestor','assistant')=='assistant']
            tr.append(e)
        elif x['role']=='tool' and x.get('requestor','assistant')=='assistant':
            tr.append({'role':'tool','content':c,'tool_call_id':x.get('id')})
    first=next((t['content'] for t in tr if t['role']=='human'),'')
    last=[t['content'] for t in tr if t['role']=='ai' and t['content'].strip()]
    (R/f'{name}.native.jsonl').write_text(json.dumps({'agent':name,'input_id':'task'+str(s['task_id'])[:40],'input':first,'output':last[-1] if last else '','trace':tr})+'\n')
    m2=dict(m); m2.update(run=name,source='tau2-bench data/tau2/results/final/'+f,licence='MIT',benchmark='tau2-telecom',harness=model,success=ok,score=(s['reward_info'] or {}).get('reward'),status=s.get('termination_reason'))
    out.append(m2)
    if not ok:
        ri=s['reward_info'] or {}
        acts=[(a.get('action',{}).get('name'),a.get('action_match')) for a in (ri.get('action_checks') or [])]
        envs=[(e.get('env_assertion',{}).get('func_name'),e.get('met')) for e in (ri.get('env_assertions') or [])]
        calls=[(t['name'],json.dumps(t['args'])[:80]) for t in tr if t['role']=='ai' for t in t.get('tool_calls',[])]
        print('##',name,s['task_id'][:70],s.get('termination_reason'),'db',(ri.get('db_check') or {}).get('db_match'),'acts',[a for a in acts if not a[1]],'env',[e for e in envs if not e[1]])
        print('  calls',[c[0] for c in calls][-10:], [c for c in calls if c[0] in ('refuel_data','send_payment_request','resume_line','enable_roaming')]); print('  last',(last[-1] if last else '')[:140].replace(chr(10),' '))
json.dump(out,open(H/'manifest.json','w'),indent=1)
print(len(out), sum(not x['success'] for x in out))
