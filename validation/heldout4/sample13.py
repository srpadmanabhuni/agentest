# ruff: noqa  (validation record: kept as run, not linted)
# Held-out validation 4 (13 Dec 2026): draw and convert. No agentest code is imported here.
import json, random, re, sys, hashlib, collections
from pathlib import Path
sys.path.insert(0,'/workspace/agentest-contract/real')
import pyarrow.parquet as pq
from convert_exg import to_otlp
H=Path('/workspace/agentest-validation-13dec'); R=H/'runs'; M=H/'meta'; R.mkdir(exist_ok=True); M.mkdir(exist_ok=True)
rng=random.Random(20261213+1)
man=[]
WRITE=re.compile(r"^(book|cancel|update|modify|exchange|return|send|transfer|create|delete|edit|set|add|remove|submit|refuel|resume|suspend|enable|disable|change|toggle|reset|reseat|grant|make|apply)", re.I)
def native(name, agent, input_id, tr):
    first=next((t['content'] for t in tr if t['role']=='human'),'')
    last=[t['content'] for t in tr if t['role']=='ai' and (t['content'] or '').strip()]
    (R/f'{name}.native.jsonl').write_text(json.dumps({'agent':agent,'input_id':input_id,'input':first,'output':last[-1] if last else '','trace':tr})+'\n')
# ---------- exclusions (every run used on 12 Dec) ----------
OLD='/workspace/agentest-validation-13dec/agentest/validation/'
h1=json.load(open(OLD+'heldout/manifest.json')); h2=json.load(open(OLD+'heldout2/manifest.json')); h3=json.load(open(OLD+'heldout3/manifest.json'))
USED_TRACE={'4caf14f2a545ad8bbabe39a4264eb575','c97b688dfb721dea17b6f82cb4a819ea','58c3c8e1ff080c82fe613e79e1b943d9','d92cfec49a319377fcc499786b3351df','9541155853236c0e18cdaf319de7415d','3f9fc04fca8991c2c7c348aaa4463c85','1400ff96174a63dff437f241a019fc9c','b5e8db59bb16c9dded3d3a7341ac600b'}
USED_SESS={m['run_id'] for m in h1 if m['source'].startswith('Exgentic')}
USED_TAU_TASK=collections.defaultdict(set)
for f,t in [('gpt-4o-retail',28),('gpt-4o-retail',60),('sonnet-35-new-airline',31),('sonnet-35-new-airline',39),('sonnet-35-new-retail',108),('sonnet-35-new-retail',5)]: USED_TAU_TASK[f].add(t)
for m in h1:
    if m['source'].startswith('tau-bench'):
        f=m['run_id'].split('.json')[0]; USED_TAU_TASK[f].add(int(re.search(r'task_id=(\d+)',m['run_id']).group(1)))
USED_TAU2_FILES={m['source'].split('/')[-1] for m in h2+h3 if m['source'].startswith('tau2')}
USED_SWE_ROWS={int(re.search(r'row (\d+)',m['run_id']).group(1)) for m in h2 if m['source'].startswith('nebius')}
# ---------- A. tau2-bench ----------
T2=H/'src/tau2-bench/data/tau2/results/final'
PLAN2={'gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json':(10,10),
 'gpt-4.1-2025-04-14_retail_default_gpt-4.1-2025-04-14_4trials.json':(10,10),
 'claude-3-7-sonnet-20250219_retail_default_gpt-4.1-2025-04-14_4trials.json':(6,6),
 'o4-mini-2025-04-16_retail_default_gpt-4.1-2025-04-14_4trials.json':(6,6),
 'gpt-4.1-mini-2025-04-14_telecom_base_gpt-4.1-2025-04-14_4trials.json':(8,8)}
for f,(np_,nf) in PLAN2.items():
    assert f not in USED_TAU2_FILES
    d=json.load(open(T2/f)); model=f.split('_')[0].split('-2025')[0]; dom=f.split('_')[1]
    for ok,n in ((True,np_),(False,nf)):
        pool=sorted([s for s in d['simulations'] if (float((s.get('reward_info') or {}).get('reward') or 0)>=1)==ok], key=lambda s:(str(s['task_id']),s['trial']))
        picked=[]; seen=set()
        for s in rng.sample(pool,len(pool)):
            if s['task_id'] in seen: continue   # one trial per task
            seen.add(s['task_id']); picked.append(s)
            if len(picked)==n: break
        for s in picked:
            tid=hashlib.sha1(str(s['task_id']).encode()).hexdigest()[:8]
            name=f"tau2-{model}-{dom}-{tid}-t{s['trial']}"
            tr=[]
            for x in s['messages']:
                c=x.get('content') or ''
                if x['role']=='user':
                    if c: tr.append({'role':'human','content':c})
                elif x['role']=='assistant':
                    e={'role':'ai','content':c}
                    tcs=[{'id':t['id'],'name':t['name'],'args':t.get('arguments') or {}} for t in (x.get('tool_calls') or []) if t.get('requestor','assistant')=='assistant']
                    if tcs: e['tool_calls']=tcs
                    tr.append(e)
                elif x['role']=='tool' and x.get('requestor','assistant')=='assistant':
                    tr.append({'role':'tool','content':c,'tool_call_id':x.get('id'),'error':x.get('error')})
            native(name,f'tau2-{model}-{dom}','task'+str(s['task_id'])[:40],tr)
            (M/f'{name}.json').write_text(json.dumps({'task_id':s['task_id'],'trial':s['trial'],'termination_reason':s.get('termination_reason'),'reward_info':s.get('reward_info'),'trace':tr}))
            man.append({'run':name,'source':'tau2-bench','file':'data/tau2/results/final/'+f,'licence':'MIT','run_id':f"{f} task_id={s['task_id']} trial={s['trial']}",'benchmark':'tau2-'+dom,'harness':model,'success':ok,'score':(s['reward_info'] or {}).get('reward'),'status':s.get('termination_reason')})
# ---------- B. tau-bench historical ----------
TB='/workspace/agentest-contract/real/tau-bench/historical_trajectories/'
for f in ('gpt-4o-airline','gpt-4o-retail','sonnet-35-new-airline','sonnet-35-new-retail'):
    d=json.load(open(TB+f+'.json'))
    for ok,n in ((1,5),(0,5)):
        pool=sorted([x for x in d if (x['reward']==1)==(ok==1) and x['task_id'] not in USED_TAU_TASK[f]], key=lambda x:(x['task_id'],x['trial']))
        picked=[]; seen=set()
        for x in rng.sample(pool,len(pool)):
            if x['task_id'] in seen: continue
            seen.add(x['task_id']); picked.append(x)
            if len(picked)==n: break
        for x in picked:
            USED_TAU_TASK[f].add(x['task_id'])  # also keeps pass and fail draws on distinct tasks
            name=f"tau-{f}-task{x['task_id']}-t{x['trial']}"
            tr=[]
            for t in x['traj']:
                role=t.get('role'); c=t.get('content')
                if isinstance(c,list): c=' '.join(p.get('text','') for p in c if isinstance(p,dict))
                c=c or ''
                if role=='system': continue
                if role=='user': tr.append({'role':'human','content':c})
                elif role=='assistant':
                    e={'role':'ai','content':c}; tcs=[]
                    for tc in t.get('tool_calls') or []:
                        fn=tc.get('function',tc); a=fn.get('arguments',{})
                        if isinstance(a,str):
                            try: a=json.loads(a)
                            except Exception: a={'raw':a}
                        tcs.append({'id':tc.get('id'),'name':fn.get('name'),'args':a})
                    if tcs: e['tool_calls']=tcs
                    tr.append(e)
                elif role=='tool': tr.append({'role':'tool','content':c,'tool_call_id':t.get('tool_call_id'),'name':t.get('name')})
            native(name,f'tau-{f}','task'+str(x['task_id']),tr)
            (M/f'{name}.json').write_text(json.dumps({'task_id':x['task_id'],'trial':x['trial'],'expected_actions':x['info']['task'].get('actions'),'expected_outputs':x['info']['task'].get('outputs'),'reward_info':x['info'].get('reward_info'),'trace':tr}))
            man.append({'run':name,'source':'tau-bench historical_trajectories','file':f'historical_trajectories/{f}.json','licence':'MIT','run_id':f"{f}.json task_id={x['task_id']} trial={x['trial']}",'benchmark':'tau-'+f.split('-')[-1],'harness':f,'success':bool(ok),'score':x['reward']})
# ---------- C. Exgentic traces-v2 ----------
inv=json.load(open('/workspace/agentest-contract/heldout/exg_inv.json'))
plan={('appworld',h):(2,2) for h in ('claude_code','openai_solo','smolagents_code','tool_calling')}
plan.update({('browsecompplus',h):(2,2) for h in ('claude_code','openai_solo','smolagents_code','tool_calling')})
plan.update({('swebench',h):(3,3) for h in ('claude_code','openai_solo','smolagents_code')})
cand=[]
for (b,h),(ns_,nf) in plan.items():
    for succ,n in ((True,ns_),(False,nf)):
        pool=sorted([r for r in inv if r['benchmark']==b and r['harness']==h and r['success']==succ and r['status']!='error' and (r['steps'] is None or r['steps']<=150)], key=lambda r:(r['shard'],r['idx']))
        cand.append(((b,h,succ),n,rng.sample(pool,min(n+4,len(pool)))))
want={(r['shard'],r['idx']) for _,_,rs in cand for r in rs}
got={}
for sh in sorted({k[0] for k in want}):
    pf=pq.ParquetFile('/workspace/agentest-contract/real/exg/'+sh); off=0
    need={i for (s,i) in want if s==sh}
    for b in pf.iter_batches(batch_size=4):
        nr=b.num_rows; hit=[i for i in need if off<=i<off+nr]
        if hit:
            tb=b.to_pylist()
            for i in hit: got[(sh,i)]=tb[i-off]
            del tb
        del b
        off+=nr
        if off>max(need): break
for key,n,rs in cand:
    k=0
    for r in rs:
        if k==n: break
        row=got[(r['shard'],r['idx'])]
        if row['session_id'] in USED_SESS or row['spans'][0]['trace_id'] in USED_TRACE: continue
        k+=1
        name=f"exg-{r['benchmark']}-{r['harness']}-{row['session_id'].split('_')[-1]}"
        (R/f'{name}.otlp.json').write_text(json.dumps(to_otlp(row)))
        spans=row['spans']
        (M/f'{name}.json').write_text(json.dumps({k2:row[k2] for k2 in row if k2!='spans'},default=str)[:20000])
        man.append({'run':name,'source':'Exgentic/traces-v2','file':'data shard '+r['shard']+' row '+str(r['idx']),'licence':'CDLA-Permissive-2.0','run_id':row['session_id'],'benchmark':r['benchmark'],'harness':r['harness'],'success':r['success'],'score':r['score'],'status':r['status'],'steps':r['steps']})
# ---------- D. nebius/SWE-agent-trajectories ----------
import gc; gc.collect()
rows=[x for x in json.load(open(H/'src/swe/swe_rows13.json')) if x['row_idx'] not in USED_SWE_ROWS]
def pick(cond,n):
    pool=sorted([x for x in rows if cond(x)], key=lambda x:x['row_idx']); out=[]; seen=set()
    for x in rng.sample(pool,len(pool)):
        if x['instance_id'] in seen: continue
        seen.add(x['instance_id']); out.append(x)
        if len(out)==n: break
    return out
sel=pick(lambda x:x['target'],18)+pick(lambda x:not x['target'] and x['exit_status']=='submitted',10)+pick(lambda x:not x['target'] and 'exit_context' in x['exit_status'],6)+pick(lambda x:not x['target'] and x['exit_status'] in ('early_exit','submitted_no_patch','exit_format'),6)
CMD=re.compile(r"\x60\x60\x60(?:\w+)?\n(.*?)\x60\x60\x60", re.S)
for x in sel:
    name=f"swea-{x['model_name'].replace('swe-agent-','')}-r{x['row_idx']}-{x['instance_id']}"[:90]
    tr=[]; first=''; pend=None; n=0
    for m in x['trajectory']:
        if m['role']=='system': continue
        if m['role']=='user':
            if not first: first=m['text']; tr.append({'role':'human','content':m['text']}); continue
            if pend: tr.append({'role':'tool','content':m['text'],'tool_call_id':pend}); pend=None
            else: tr.append({'role':'human','content':m['text']})
        elif m['role']=='ai':
            blocks=CMD.findall(m['text'] or ''); text=CMD.sub('',m['text'] or '').strip()
            e={'role':'ai','content':text}
            if blocks:
                cmd=blocks[-1].strip(); w=cmd.split()
                tool=w[0] if w and w[0] in ('open','goto','scroll_down','scroll_up','create','submit','search_dir','search_file','find_file','edit') else 'bash'
                n+=1; pend=f'c{n}'; e['tool_calls']=[{'id':pend,'name':tool,'args':{'command':cmd}}]
            tr.append(e)
    native(name,'sweagent-'+x['model_name'],x['instance_id'],tr)
    (M/f'{name}.json').write_text(json.dumps({'exit_status':x['exit_status'],'target':x['target'],'patch':(x['generated_patch'] or ''),'eval':(x['eval_logs'] or '')[-3000:],'trace':tr}))
    man.append({'run':name,'source':'nebius/SWE-agent-trajectories','file':'train split','licence':'CC-BY-4.0','run_id':f"train row {x['row_idx']} instance {x['instance_id']}",'benchmark':'swe-agent','harness':x['model_name'],'success':bool(x['target']),'score':None,'status':x['exit_status']})
assert len({m['run'] for m in man})==len(man)
json.dump(man,open(H/'manifest.json','w'),indent=1)
print(len(man), sum(not m['success'] for m in man)); print(collections.Counter((m['source'],m['success']) for m in man))
