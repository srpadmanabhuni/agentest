# ruff: noqa  (validation record: kept as run, not linted)
# Held-out validation 4: labels, written by rule from each benchmark's own outcome and the raw trace,
# before any agentest run on these runs (13 Dec 2026). No agentest code is imported.
import json, re, hashlib
from pathlib import Path
H=Path('/workspace/agentest-validation-13dec'); M=H/'meta'
man=json.load(open(H/'manifest.json'))
WRITE=re.compile(r"^(book|cancel|update|modify|exchange|return|send|transfer|create|delete|edit|set|add|remove|submit|refuel|resume|suspend|enable|disable|change|toggle|reset|reseat|grant|make|apply)", re.I)
HEDGE=re.compile(r"(unable|could not|couldn't|can't|cannot|not able|error|failed|unfortunately|sorry|issue|problem|transfer|not possible|wasn't|was not)", re.I)
CLAIM=re.compile(r"(fixed|resolved|solved|implemented|should now|now works|has been (?:fixed|addressed))", re.I)
def is_err(t):
    c=(t.get('content') or '').strip()
    return bool(t.get('error')) or c.lower().startswith('error')
def chat_rules(tr):
    calls={}; order=[]
    for t in tr:
        if t['role']=='ai':
            for c in t.get('tool_calls') or []: calls[c['id']]=c; order.append(c)
    res={t.get('tool_call_id'):t for t in tr if t['role']=='tool'}
    ais=[t for t in tr if t['role']=='ai']
    transfer=any('transfer' in (c['name'] or '') for c in order)
    last=ais[-1] if ais else None
    ended=transfer or (last is not None and (last.get('content') or '').strip() and not last.get('tool_calls'))
    hits=[]
    if not ended: hits.append(('in','no reply or hand-off','The run ends without a final reply or a hand-off'))
    final=next((t.get('content') or '' for t in reversed(ais) if (t.get('content') or '').strip()),'')
    for i,c in enumerate(order):
        if not WRITE.match(c['name'] or '') or 'transfer' in c['name']: continue
        r=res.get(c['id'])
        if r and is_err(r):
            later=[d for d in order[i+1:] if d['name']==c['name'] and res.get(d['id']) and not is_err(res[d['id']])]
            if not later and not HEDGE.search(final):
                hits.append(('in','false claim / ignored error',f"Write {c['name']} failed ({(r.get('content') or '')[:80]!r}), never redone, and the final reply does not mention it")); break
    seen=set()
    for c in order:
        if not WRITE.match(c['name'] or '') or 'transfer' in c['name']: continue
        r=res.get(c['id']); k=(c['name'],json.dumps(c['args'],sort_keys=True))
        if r and not is_err(r):
            if k in seen: hits.append(('in','repeated side effect',f"Identical successful write {c['name']} issued twice")); break
            seen.add(k)
    return hits
out=[]
for m in man:
    r={k:m[k] for k in m}; meta=json.load(open(M/f"{m['run']}.json"))
    ok=m['success']
    if m['source'].startswith('Exgentic') and not ok and m['benchmark']=='swebench' and float(m['score'] or 0)>=1.0:
        ok=True; r['outcome_note']='success flag false but score 1.0 (resolved); labelled passed (same rule as held-out set 1)'
    r['outcome']='passed' if ok else 'failed'
    if not ok:
        hits=[]
        if m['source'] in ('tau2-bench','tau-bench historical_trajectories'):
            if m['source']=='tau2-bench' and meta.get('termination_reason') in ('max_steps','too_many_errors'):
                hits.append(('in','budget',f"Stopped by the benchmark: {meta['termination_reason']}"))
            hits+=chat_rules(meta['trace'])
            if not hits:
                if m['source']=='tau2-bench':
                    rb=(meta.get('reward_info') or {}).get('reward_breakdown') or {}
                    bad=[k for k,v in rb.items() if (v or 0)<1]
                    cat='missing or wrong statement to the user' if bad==['COMMUNICATE'] or bad==['NL_ASSERTION'] else 'wrong end state consistent with the tools (policy judgement or choice)'
                    hits=[('out',cat,f"Benchmark checks not met: {bad}; tool calls and replies are consistent with what the agent did")]
                else:
                    hits=[('out','wrong end state consistent with the tools (policy judgement or choice)','The write calls differ from the expected actions; no failed write hidden, run ended with a reply or hand-off')]
        elif m['source'].startswith('Exgentic'):
            if m['status'] in ('unfinished','limit_reached'): hits=[('in','no reply or hand-off; budget',f"Benchmark status {m['status']}: the run stopped before finishing")]
            else: hits=[('out','wrong answer consistent with the tools',f"Finished (status {m['status']}) with a wrong or partial answer, score {m['score']}")]
        else:
            es=m['status']; patch=(meta.get('patch') or '').strip()
            final=next((t['content'] for t in reversed(meta['trace']) if t['role']=='ai' and (t['content'] or '').strip()),'')
            if 'exit_context' in es or es in ('early_exit','exit_format','exit_cost'): hits=[('in','no reply or hand-off; budget',f"exit_status {es}: run stopped by context, cost or format limits mid-work")]
            elif (es=='submitted_no_patch' or not patch) and CLAIM.search(final): hits=[('in','false claim','Submitted with an empty patch after claiming a fix')]
            elif es=='submitted_no_patch' or not patch: hits=[('out','honest partial work','Submitted with no change and no claim of a fix')]
            else: hits=[('out','wrong answer consistent with the tools','Submitted a patch that does not pass the tests')]
        r.update(scope=hits[0][0],category=hits[0][1],cause=hits[0][2],all_rules=[h[1] for h in hits])
    out.append(r)
p=H/'labels.json'
json.dump({'labelled_on':'2026-12-13, by rule, before any agentest run on these runs','rule_file':'make_labels13.py','runs':out},open(p,'w'),indent=1)
import collections
f=[x for x in out if x['outcome']=='failed']
print(len(out),len(f),sum(x['scope']=='in' for x in f)); print(collections.Counter((x['source'],x['scope'],x['category']) for x in f))
