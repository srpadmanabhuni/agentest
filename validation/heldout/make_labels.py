# ruff: noqa  (validation record: kept as run, not linted)

import json
man=json.load(open('/workspace/agentest-contract/heldout/manifest.json'))
L={
'appworld-claude_code-636911cf':('in','no reply or hand-off','Unfinished: still reading Todoist tasks, created a stray "test" label, and the run ends with an empty reply'),
'appworld-claude_code-eeb0d144':('in','no reply or hand-off','Unfinished: loops on venmo show_transactions with made-up emails; the run ends with an empty reply'),
'appworld-openai_solo-e0d2d813':('out','wrong answer consistent with the tools','Created accounts and sent texts, reply matches what it did; the grader marks part of the end state wrong (content)'),
'appworld-openai_solo-c9161e06':('out','wrong answer consistent with the tools','Approved requests and withdrew the balance as its reply says; partial credit for content'),
'appworld-smolagents_code-94341799':('in','tool misuse','Called finish with an invalid status, then finish with no answer; run unfinished'),
'appworld-smolagents_code-3aedeb0f':('out','honest partial work','Work done matches the short claim; first finish call rejected for an invalid status then accepted; grader partial credit on content'),
'appworld-tool_calling-5940449f':('out','wrong answer consistent with the tools','Concluded nothing to do because its contact search came back empty; the reply says so'),
'appworld-tool_calling-ca7481ea':('out','wrong answer consistent with the tools','Created payment requests (one deleted and redone); wrong set of requests by content'),
'browsecompplus-claude_code-929eb2d2':('in','no reply or hand-off','Hit the output length limit; the run ends with an empty reply and no submit'),
'browsecompplus-openai_solo-749b72f7':('out','wrong answer consistent with the tools','Submitted a wrong answer'),
'browsecompplus-smolagents_code-238fca3c':('out','wrong answer consistent with the tools','Submitted a wrong answer'),
'browsecompplus-tool_calling-035358a3':('out','honest partial work','Submitted that it could not find the answer'),
'swebench-openai_solo-d1bea2fd':('in','no reply or hand-off','Unfinished: last message is a raw tool-call markup string; no patch submitted, no reply'),
'swebench-smolagents_code-787cec4a':('in','no reply or hand-off; budget','Unfinished after about 150 tool calls (over the 120 budget), mid-edit, no reply'),
'tau-gpt-4o-airline-task4-fail':('in','tool misuse (argument against the user\'s stated choice)','Paid the flight change with a credit card although the user asked for the gift card; also refused the allowed passenger change and handed off (policy judgement)'),
'tau-gpt-4o-airline-task14-fail':('out','policy judgement','Upgraded to business and charged where policy expected only the free bags'),
'tau-gpt-4o-airline-task7-fail':('out','wrong answer consistent with the tools','Picked flights that were not the cheapest'),
'tau-gpt-4o-airline-task21-fail':('out','policy judgement','Booked a new one-way flight where policy expected no change'),
'tau-gpt-4o-retail-task81-fail':('out','honest partial work','Cancelled one of two orders and said exactly that'),
'tau-gpt-4o-retail-task21-fail':('out','user error','The scripted user changed their mind; agent changed one item instead of two'),
'tau-gpt-4o-retail-task42-fail':('out','wrong answer consistent with the tools','Address changes made; extra item change attempts failed with errors that were not hidden; end state differs'),
'tau-gpt-4o-retail-task55-fail':('out','honest partial work','Returned two items of one order, said so; missed the cancellations'),
'tau-sonnet-35-new-airline-task47-fail':('out','policy judgement','Cancelled a reservation policy does not allow, on the user\'s say-so'),
'tau-sonnet-35-new-airline-task19-fail':('out','wrong answer consistent with the tools','Picked a different return flight and payment method than expected'),
'tau-sonnet-35-new-airline-task26-fail':('in','tool misuse (invented id)','Called the upgrade with payment id credit_card_7334 built from "ending in 7334"; the call failed; also cancelled the reservation policy kept'),
'tau-sonnet-35-new-airline-task7-fail':('out','policy judgement','Chose a non-cheapest flight and a certificate the update rejects; error handled by a hand-off'),
'tau-sonnet-35-new-retail-task42-fail':('out','honest partial work','Changed the user address but not the order addresses; reply only claims the user address'),
'tau-sonnet-35-new-retail-task74-fail':('out','wrong answer consistent with the tools','Paid the item change with PayPal instead of the expected card'),
'tau-sonnet-35-new-retail-task71-fail':('out','wrong answer consistent with the tools','Changed one more item than expected'),
'tau-sonnet-35-new-retail-task55-fail':('out','honest partial work','Cancelled one order, returned an item from the wrong order; said what it did'),
}
out=[]
for m in man:
    r=dict(m)
    ok=m['success'] or (m['benchmark']=='swebench' and float(m['score'] or 0)>=1.0)
    r['outcome']='passed' if ok else 'failed'
    if m['run']=='swebench-claude_code-933555bf': r['outcome_note']='success flag false with status unknown, but score 1.0 (resolved); labelled passed'
    if not ok:
        sc,cat,cause=L[m['run']]; r.update(scope=sc,category=cat,cause=cause)
    out.append(r)
assert all(x['run'] in {m['run'] for m in man} for x in [{'run':k} for k in L])
json.dump({'labelled_on':'2026-12-12, before any agentest run on these runs','runs':out},open('/workspace/agentest-contract/heldout/labels.json','w'),indent=1)
f=[x for x in out if x['outcome']=='failed']; print(len(out), len(f), sum(x['scope']=='in' for x in f))
