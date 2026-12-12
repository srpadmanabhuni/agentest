# ruff: noqa  (validation record: kept as run, not linted)

import json,sys
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout')
man=json.load(open(H/'manifest.json'))
def av(a):
    v=a['value']; return next(iter(v.values()))
for m in man:
    if m['success']: continue
    n=m['run']; out=[f"== {n} score={m['score']} status={m.get('status')}"]
    if n.startswith('tau'):
        x=json.load(open(H/'runs'/f'{n}.tau.json'))
        task=x['info'].get('task',{})
        exp=[(a['name'],a.get('kwargs') or a.get('arguments')) for a in task.get('actions',[])]
        did=[]
        for t in x['traj']:
            for tc in (t.get('tool_calls') or []):
                fn=tc.get('function',tc); did.append((fn.get('name'),fn.get('arguments')))
        last=[t for t in x['traj'] if t.get('role')=='assistant' and t.get('content')]
        out.append('instr: '+str(task.get('instruction',''))[:300])
        out.append('expected: '+json.dumps([e for e in exp if not str(e[0]).startswith(('get_','find_','list_','search','calculate','think'))])[:500])
        out.append('did: '+json.dumps([d for d in did if not str(d[0]).startswith(('get_','find_','list_','search','calculate','think'))])[:500])
        out.append('last: '+(last[-1]['content'][:200] if last else ''))
        errs=[t['content'][:80] for t in x['traj'] if t.get('role')=='tool' and str(t.get('content','')).startswith('Error')]
        out.append('tool errors: '+json.dumps(errs)[:250])
    else:
        d=json.load(open(H/'runs'/f'{n}.otlp.json')); sp=d['resourceSpans'][0]['scopeSpans'][0]['spans']
        sp.sort(key=lambda s:int(s['startTimeUnixNano']))
        tools=[];lastmsg=''
        for s in sp:
            a={x['key']:av(x) for x in s['attributes']}
            if s['name'].startswith('execute_tool'):
                tools.append(f"{a.get('gen_ai.tool.name')}({str(a.get('gen_ai.tool.call.arguments',''))[:90]}) -> {str(a.get('gen_ai.tool.call.result',''))[:110]}"+(' [SPANERR]' if s.get('status',{}).get('code') in (2,'STATUS_CODE_ERROR') else ''))
            om=a.get('gen_ai.output.messages')
            if om: lastmsg=str(om)[-260:]
        out.append(f'{len(tools)} tool calls; last 4:'); out+= ['  '+t for t in tools[-4:]]
        out.append('last output msg: '+lastmsg)
    print('\n'.join(out))
