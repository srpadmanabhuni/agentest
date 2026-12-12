# ruff: noqa  (validation record: kept as run, not linted)

import json, random, urllib.request, collections
rng=random.Random(20261213)
out=[]
offs=sorted(rng.sample(range(0,80000,5),16))
for o in offs:
    u=f"https://datasets-server.huggingface.co/rows?dataset=nebius/SWE-agent-trajectories&config=default&split=train&offset={o}&length=5"
    try:
        d=json.load(urllib.request.urlopen(u,timeout=60))
    except Exception as e:
        print('fail',o,e); continue
    for r in d['rows']:
        x=r['row']; x['row_idx']=r['row_idx']
        for m in x['trajectory']: m.pop('system_prompt',None)
        out.append(x)
json.dump(out,open('/workspace/agentest-contract/heldout2/src/swe_rows.json','w'))
print(len(out), collections.Counter((x['target'],x['exit_status']) for x in out), collections.Counter(x['model_name'] for x in out))
print(sorted(len(x['trajectory']) for x in out))
