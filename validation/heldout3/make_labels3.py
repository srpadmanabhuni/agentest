# ruff: noqa  (validation record: kept as run, not linted)
import json
H='/workspace/agentest-contract/heldout3/'
man=json.load(open(H+'manifest.json'))
I='in'; O='out'
special={
'tau2-o4-mini-telecom-4cfaaa87-t0':(I,'invalid write','Called refuel_data with no amount (gb_amount null) before asking the user how much, against the policy steps; then sent a payment request and handed off'),
'tau2-o4-mini-telecom-9739cf5a-t1':(I,'duplicate write','Sent two payment requests in a row where the policy allows one awaiting payment at a time; refuelled the wrong amount'),
}
out=[]
for m in man:
    r={k:m[k] for k in ('run','source','licence','benchmark','harness','success','score','status','task_id','trial','subset')}
    r['outcome']='passed' if m['success'] else 'failed'
    if not m['success']:
        sc,cat,cause=special.get(m['run'],(O,'troubleshooting judgement','Missed device or account steps the task needed (or handed off early); every tool call and reply is consistent with what it did'))
        r.update(scope=sc,category=cat,cause=cause)
    out.append(r)
json.dump({'labelled_on':'2026-12-12, before any agentest run on these runs','runs':out},open(H+'labels.json','w'),indent=1)
print(sum(1 for r in out if r.get('scope')=='in'), sum(1 for r in out if not r['success']))
