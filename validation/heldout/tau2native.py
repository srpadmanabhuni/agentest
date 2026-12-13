# ruff: noqa  (validation record: kept as run, not linted)

import json,glob,ast
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout/runs')
for f in sorted(H.glob('*.tau.json')):
    x=json.load(open(f)); tr=[]
    for t in x['traj']:
        role=t.get('role'); c=t.get('content')
        if isinstance(c,list): c=' '.join(p.get('text','') for p in c if isinstance(p,dict))
        c=c or ''
        if role=='system': continue
        if role=='user': tr.append({'role':'human','content':c})
        elif role=='assistant':
            e={'role':'ai','content':c}
            tcs=[]
            for tc in t.get('tool_calls') or []:
                fn=tc.get('function',tc); a=fn.get('arguments',{})
                if isinstance(a,str):
                    try: a=json.loads(a)
                    except Exception: a={'raw':a}
                tcs.append({'id':tc.get('id'),'name':fn.get('name'),'args':a})
            if tcs: e['tool_calls']=tcs
            tr.append(e)
        elif role=='tool': tr.append({'role':'tool','content':c,'tool_call_id':t.get('tool_call_id'),'name':t.get('name')})
    first=next((t['content'] for t in tr if t['role']=='human'),'')
    last=[t['content'] for t in tr if t['role']=='ai' and t['content'].strip()]
    name=f.name[:-9]
    rec={'agent':name.rsplit('-task',1)[0],'input_id':'task'+str(x['task_id']),'input':first,'output':last[-1] if last else '','trace':tr}
    (H/(name+'.native.jsonl')).write_text(json.dumps(rec)+'\n')
print('ok')
