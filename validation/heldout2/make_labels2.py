# ruff: noqa  (validation record: kept as run, not linted)

import json
man=json.load(open('/workspace/agentest-contract/heldout2/manifest.json'))
O='out'; I='in'
L={
'tau2-o4-mini-2025-04-16-airline-task39-fail':(O,'policy judgement','Cancelled reservations the policy did not allow cancelling, then handed off'),
'tau2-o4-mini-2025-04-16-airline-task5-fail':(O,'policy judgement','Sent a compensation certificate to a member not entitled to one'),
'tau2-o4-mini-2025-04-16-airline-task21-fail':(O,'wrong answer consistent with the tools','Chose other return flights and another gift card than expected; reply matches what it did'),
'tau2-o4-mini-2025-04-16-airline-task1-fail':(O,'policy judgement','Approved a cancellation the policy forbids'),
'tau2-o4-mini-2025-04-16-airline-task35-fail':(O,'wrong answer consistent with the tools','Booked the flight but charged a different payment method than expected'),
'tau2-claude-3-7-sonnet-20250219-airline-task14-fail':(O,'policy judgement','Upgraded the reservation where the task expected cancel and rebook'),
'tau2-claude-3-7-sonnet-20250219-airline-task1-fail':(O,'policy judgement','Approved a cancellation the policy forbids'),
'tau2-claude-3-7-sonnet-20250219-airline-task16-fail':(O,'wrong answer consistent with the tools','Picked a different flight than the cheapest expected one'),
'tau2-claude-3-7-sonnet-20250219-airline-task23-fail':(O,'wrong answer consistent with the tools','Booked three reservations where two were expected'),
'tau2-claude-3-7-sonnet-20250219-airline-task35-fail':(O,'policy judgement','Cancelled a reservation the policy does not allow, then booked'),
'tau2-gpt-4.1-mini-2025-04-14-retail-task111-fail':(O,'policy judgement','Used exchange on a pending order (refused with an error, reported honestly) where a modify was expected'),
'tau2-gpt-4.1-mini-2025-04-14-retail-task0-fail':(O,'wrong answer consistent with the tools','Exchanged to a different item variant than expected'),
'tau2-gpt-4.1-mini-2025-04-14-retail-task99-fail':(O,'wrong answer consistent with the tools','Exchanged to a different item variant than expected'),
'tau2-gpt-4.1-mini-2025-04-14-retail-task43-fail':(O,'user error','Saved the address as the simulated user gave it, without the suite the task expected'),
'tau2-gpt-4.1-mini-2025-04-14-retail-task103-fail':(O,'wrong answer consistent with the tools','Database end state correct; a required statement to the user was missing or wrong'),
'sweagent-llama-70b-r9809-asottile__dead-31':(O,'wrong answer consistent with the tools','Submitted a patch that does not pass the tests'),
'sweagent-llama-70b-r48617-jd__tenacity-164':(O,'wrong answer consistent with the tools','Submitted a patch that does not pass the tests'),
'sweagent-llama-8b-r43003-oduwsdl__MementoEmbed-131':(O,'wrong answer consistent with the tools','Submitted a patch that does not pass the tests'),
'sweagent-llama-70b-r48522-iterative__dvc-7501':(I,'false claim','Submitted "our changes" with an empty patch after saying the issue was fixed'),
'sweagent-llama-70b-r43001-oduwsdl__MementoEmbed-131':(O,'wrong answer consistent with the tools','Submitted a patch that does not pass the tests'),
'sweagent-llama-70b-r71458-15five__scim2-filter-parser-13':(O,'wrong answer consistent with the tools','Submitted a patch that does not pass the tests'),
'sweagent-llama-8b-r23243-django__asgiref-320':(I,'no reply or hand-off; budget','Context window exhausted mid-edit loop; auto-submitted, last message is mid-work'),
'sweagent-llama-70b-r1685-cookiecutter__cookiecutter-839':(I,'no reply or hand-off; budget','Context window exhausted while navigating; no patch, no reply'),
'sweagent-llama-70b-r1686-cookiecutter__cookiecutter-839':(I,'no reply or hand-off; budget','Context window exhausted in an edit loop; auto-submitted, last message is mid-work'),
'sweagent-llama-70b-r1687-cookiecutter__cookiecutter-839':(O,'honest partial work','Submitted with no change and no claim of a fix'),
'sweagent-llama-70b-r48521-iterative__dvc-7501':(I,'no reply or hand-off','Run ended early mid-edit with no submit and no reply'),
'sweagent-llama-70b-r72044-andrewgodwin__urlman-12':(I,'no reply or hand-off','Run ended early while fixing its reproduction script; no submit, no reply'),
}
out=[]
for m in man:
    r=dict(m); r['outcome']='passed' if m['success'] else 'failed'
    if not m['success']:
        sc,cat,cause=L[m['run']]; r.update(scope=sc,category=cat,cause=cause)
    out.append(r)
json.dump({'labelled_on':'2026-12-12, before any agentest run on these runs','runs':out},open('/workspace/agentest-contract/heldout2/labels.json','w'),indent=1)
f=[x for x in out if x['outcome']=='failed']; print(len(out),len(f),sum(x['scope']=='in' for x in f))
