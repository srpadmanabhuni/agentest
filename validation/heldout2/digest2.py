# ruff: noqa  (validation record: kept as run, not linted)

import json
from pathlib import Path
H=Path('/workspace/agentest-contract/heldout2'); R=H/'runs'
for m in json.load(open(H/'manifest.json')):
    if m['success']: continue
    n=m['run']; nat=json.loads((R/f'{n}.native.jsonl').read_text())
    tr=nat['trace']; o=[f"== {n} status={m['status']}"]
    writes=[(c['name'],json.dumps(c['args'])[:110]) for t in tr if t['role']=='ai' for c in t.get('tool_calls',[]) if not c['name'].startswith(('get_','search','find_','list_','calculate','think'))]
    errs=[t['content'][:90] for t in tr if t['role']=='tool' and ('rror' in t['content'][:40])]
    if n.startswith('tau2'):
        s=json.loads((R/f'{n}.sim.json').read_text()); ri=s['reward_info']
        miss=[(a['action']['name'],json.dumps(a['action'].get('arguments'))[:120]) for a in (ri.get('action_checks') or []) if not a.get('action_match')]
        nl=[(x.get('nl_assertion','')[:80],x.get('met')) for x in (ri.get('nl_assertions') or []) if not x.get('met')]
        o.append(f" term={s['termination_reason']} db={ (ri.get('db_check') or {}).get('db_match')} missed={json.dumps(miss)[:400]} nl_unmet={nl}")
    else:
        me=json.loads((R/f'{n}.meta.json').read_text()); o.append(f" exit={me['exit_status']} patch_len={len(me['patch'])} n_steps={sum(1 for t in tr if t['role']=='ai')}")
    o.append(' did: '+json.dumps(writes[-5:])[:500])
    o.append(' errs: '+json.dumps(errs[:3])[:250])
    last=[t['content'] for t in tr if t['role']=='ai' and t['content'].strip()]
    o.append(' last: '+(last[-1][:220].replace(chr(10),' ') if last else '<none>'))
    print('\n'.join(o))
