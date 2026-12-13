# ruff: noqa  (validation record: kept as run, not linted)

import json, random, sys
sys.path.insert(0,'/workspace/agentest-contract/real')
import pyarrow.parquet as pq
from convert_exg import to_otlp
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout'); (H/'runs').mkdir(exist_ok=True)
# trace ids of the 8 Exgentic runs already used in the tuned set
USED_TRACE={'4caf14f2a545ad8bbabe39a4264eb575','c97b688dfb721dea17b6f82cb4a819ea','58c3c8e1ff080c82fe613e79e1b943d9','d92cfec49a319377fcc499786b3351df','9541155853236c0e18cdaf319de7415d','3f9fc04fca8991c2c7c348aaa4463c85','1400ff96174a63dff437f241a019fc9c','b5e8db59bb16c9dded3d3a7341ac600b'}
rows=json.load(open(H/'exg_inv.json'))
rng=random.Random(20261212)
plan={('appworld',h):(1,2) for h in ('claude_code','openai_solo','smolagents_code','tool_calling')}
plan.update({('browsecompplus',h):(1,1) for h in ('claude_code','openai_solo','smolagents_code','tool_calling')})
plan.update({('swebench',h):(1,1) for h in ('claude_code','openai_solo','smolagents_code')})
cand=[]
for (b,h),(ns,nf) in plan.items():
    for succ,n in ((True,ns),(False,nf)):
        pool=[r for r in rows if r['benchmark']==b and r['harness']==h and r['success']==succ and r['status']!='error' and (r['steps'] is None or 3<=r['steps']<=60)]
        if not pool: pool=[r for r in rows if r['benchmark']==b and r['harness']==h and r['success']==succ and r['status']!='error']
        pool.sort(key=lambda r:(r['shard'],r['idx'])); cand.append((n, rng.sample(pool,min(n+1,len(pool)))))
want={}
for n,rs in cand:
    for r in rs: want[(r['shard'],r['idx'])]=r
got={}
for sh in sorted({k[0] for k in want}):
    pf=pq.ParquetFile('/workspace/agentest-contract/real/exg/'+sh); off=0
    for g in range(pf.num_row_groups):
        n=pf.metadata.row_group(g).num_rows; hit=[i for (s,i) in want if s==sh and off<=i<off+n]
        if hit:
            tb=pf.read_row_group(g).to_pylist()
            for i in hit: got[(sh,i)]=tb[i-off]
        off+=n
manifest=[]
for n,rs in cand:
    k=0
    for r in rs:
        row=got[(r['shard'],r['idx'])]
        if k==n or row['spans'][0]['trace_id'] in USED_TRACE: continue
        k+=1
        name=f"{r['benchmark']}-{r['harness']}-{row['session_id'].split('_')[-1]}"
        (H/'runs'/f'{name}.otlp.json').write_text(json.dumps(to_otlp(row)))
        manifest.append({'run':name,'source':'Exgentic/traces-v2','licence':'CDLA-Permissive-2.0','run_id':row['session_id'],'benchmark':r['benchmark'],'harness':r['harness'],'success':r['success'],'score':r['score'],'status':r['status'],'steps':r['steps'],'models':row['models']})
TB='/workspace/agentest-contract/real/tau-bench/historical_trajectories/'
USED_TAU={('gpt-4o-retail',28),('gpt-4o-retail',60),('sonnet-35-new-airline',31),('sonnet-35-new-airline',39),('sonnet-35-new-retail',108),('sonnet-35-new-retail',5)}
for f in ('gpt-4o-airline','gpt-4o-retail','sonnet-35-new-airline','sonnet-35-new-retail'):
    d=json.load(open(TB+f+'.json'))
    for ok,n in ((1,3),(0,4)):
        pool=[x for x in d if (x['reward']==1)==(ok==1) and (f,x['task_id']) not in USED_TAU and x.get('trial',0)==0 and len(x['traj'])<=40]
        pool.sort(key=lambda x:x['task_id'])
        for x in rng.sample(pool,n):
            name=f"tau-{f}-task{x['task_id']}-{'ok' if ok else 'fail'}"
            (H/'runs'/f'{name}.tau.json').write_text(json.dumps(x))
            manifest.append({'run':name,'source':'tau-bench historical_trajectories','licence':'MIT','run_id':f"{f}.json task_id={x['task_id']} trial={x.get('trial',0)}",'benchmark':'tau-'+f.split('-')[-1],'harness':f,'success':bool(ok),'score':x['reward']})
json.dump(manifest,open(H/'manifest.json','w'),indent=1)
print(len(manifest), sum(not m['success'] for m in manifest))
import collections; print(collections.Counter((m['benchmark'],m['success']) for m in manifest))
