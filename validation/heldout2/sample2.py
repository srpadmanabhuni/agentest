# ruff: noqa  (validation record: kept as run, not linted)

import json, random, re
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout2'); R=H/'runs'; R.mkdir(exist_ok=True)
rng=random.Random(20261213); man=[]
# tau2-bench
FILES={'o4-mini-2025-04-16_airline_default_gpt-4.1-2025-04-14_4trials.json':(5,5),'claude-3-7-sonnet-20250219_airline_default_gpt-4.1-2025-04-14_4trials.json':(4,5),'gpt-4.1-mini-2025-04-14_retail_base_gpt-4.1-2025-04-14_4trials.json':(4,5)}
for f,(np_,nf) in FILES.items():
    d=json.load(open(H/'src'/f)); model=f.split('_')[0]; dom=f.split('_')[1]
    sims=[s for s in d['simulations'] if s['trial']==0 and len(s['messages'])<=60]
    for ok,n in ((True,np_),(False,nf)):
        pool=sorted([s for s in sims if (float((s.get('reward_info') or {}).get('reward') or 0)>=1)==ok], key=lambda s:str(s['task_id']))
        for s in rng.sample(pool,n):
            name=f"tau2-{model}-{dom}-task{s['task_id']}-{'ok' if ok else 'fail'}"
            tr=[]
            for m in s['messages']:
                c=m.get('content') or ''
                if m['role']=='user':
                    if c: tr.append({'role':'human','content':c})
                elif m['role']=='assistant':
                    e={'role':'ai','content':c}
                    if m.get('tool_calls'): e['tool_calls']=[{'id':t['id'],'name':t['name'],'args':t.get('arguments') or {}} for t in m['tool_calls'] if t.get('requestor','assistant')=='assistant']
                    tr.append(e)
                elif m['role']=='tool' and m.get('requestor','assistant')=='assistant':
                    tr.append({'role':'tool','content':c,'tool_call_id':m.get('id')})
            first=next((t['content'] for t in tr if t['role']=='human'),'')
            last=[t['content'] for t in tr if t['role']=='ai' and t['content'].strip()]
            (R/f'{name}.native.jsonl').write_text(json.dumps({'agent':name.rsplit('-task',1)[0],'input_id':'task'+str(s['task_id']),'input':first,'output':last[-1] if last else '','trace':tr})+'\n')
            (R/f'{name}.sim.json').write_text(json.dumps({k:s[k] for k in ('task_id','termination_reason','reward_info','duration')}))
            man.append({'run':name,'source':'tau2-bench data/tau2/results/final/'+f,'licence':'MIT','run_id':f"{f} task_id={s['task_id']} trial=0",'benchmark':'tau2-'+dom,'harness':model,'success':ok,'score':s['reward_info'].get('reward'),'status':s.get('termination_reason')})
# SWE-agent
rows=json.load(open(H/'src'/'swe_rows.json'))
def pick(cond,n):
    pool=sorted([x for x in rows if cond(x)], key=lambda x:x['row_idx']); return rng.sample(pool,min(n,len(pool)))
sel=pick(lambda x:x['target'],12)+pick(lambda x:not x['target'] and x['exit_status']=='submitted',6)+pick(lambda x:not x['target'] and 'exit_context' in x['exit_status'],3)+pick(lambda x:not x['target'] and x['exit_status'] in ('early_exit','submitted_no_patch'),3)
CMD=re.compile(r"\x60\x60\x60(?:\w+)?\n(.*?)\x60\x60\x60", re.S)
for x in sel:
    name=f"sweagent-{x['model_name'].replace('swe-agent-','')}-r{x['row_idx']}-{x['instance_id']}"[:90]
    traj=x['trajectory']; tr=[]; first=''
    pend=None; n=0
    for m in traj:
        if m['role']=='system': continue
        if m['role']=='user':
            if not first: first=m['text']; tr.append({'role':'human','content':m['text']}); continue
            if pend: tr.append({'role':'tool','content':m['text'],'tool_call_id':pend}); pend=None
            else: tr.append({'role':'human','content':m['text']})
        elif m['role']=='ai':
            blocks=CMD.findall(m['text'] or '')
            text=CMD.sub('',m['text'] or '').strip()
            e={'role':'ai','content':text}
            if blocks:
                cmd=blocks[-1].strip(); tool=cmd.split()[0] if cmd.split() and cmd.split()[0] in ('open','goto','scroll_down','scroll_up','create','submit','search_dir','search_file','find_file','edit') else 'bash'
                n+=1; pend=f'c{n}'; e['tool_calls']=[{'id':pend,'name':tool,'args':{'command':cmd}}]
            tr.append(e)
    last=[t['content'] for t in tr if t['role']=='ai' and t['content'].strip()]
    (R/f'{name}.native.jsonl').write_text(json.dumps({'agent':'sweagent-'+x['model_name'],'input_id':x['instance_id'],'input':first,'output':last[-1] if last else '','trace':tr})+'\n')
    (R/f'{name}.meta.json').write_text(json.dumps({'exit_status':x['exit_status'],'target':x['target'],'patch':(x['generated_patch'] or '')[:1500],'eval':(x['eval_logs'] or '')[-1500:]}))
    man.append({'run':name,'source':'nebius/SWE-agent-trajectories (Hugging Face)','licence':'CC-BY-4.0','run_id':f"train row {x['row_idx']} instance {x['instance_id']}",'benchmark':'swe-agent','harness':x['model_name'],'success':bool(x['target']),'score':None,'status':x['exit_status']})
json.dump(man,open(H/'manifest.json','w'),indent=1)
import collections; print(len(man), sum(not m['success'] for m in man), collections.Counter((m['benchmark'],m['success']) for m in man))
