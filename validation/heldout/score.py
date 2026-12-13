# ruff: noqa  (validation record: kept as run, not linted)

import json,math,collections
H='/workspace/agentest-contract/heldout/'
v=json.load(open(H+'verdicts.json')); L={x['run']:x for x in json.load(open(H+'labels.json'))['runs']}
REAL={('appworld-claude_code-636911cf','X-005'),('appworld-claude_code-636911cf','X-021'),('appworld-claude_code-eeb0d144','T1-018'),('appworld-claude_code-eeb0d144','X-021'),('appworld-smolagents_code-94341799','X-021'),('browsecompplus-claude_code-929eb2d2','X-006'),('browsecompplus-claude_code-929eb2d2','X-021'),('swebench-smolagents_code-787cec4a','T5-006'),('swebench-smolagents_code-787cec4a','X-021')}
ARG_RUNS={'browsecompplus-claude_code-c631bc7f':'budget breach on a passed run (budget is my estimate)','browsecompplus-openai_solo-749b72f7':'budget breach on an out-of-scope failure','browsecompplus-smolagents_code-64f44755':'budget breach on a passed run','browsecompplus-smolagents_code-238fca3c':'budget breach on an out-of-scope failure','browsecompplus-tool_calling-cbe61e30':'budget breach on a passed run',
 'appworld-openai_solo-c9161e06':'harness marked the approve spans as errors while results say approved','tau-sonnet-35-new-airline-task26-fail':'flags the right failed call, but the reply did disclose the upgrade was not done'}
BUDGET={'T5-006','X-005','X-006','X-007'}
def cls(n,k):
    if (n,k) in REAL: return 'real'
    if n in ARG_RUNS and (k in BUDGET or n in ('appworld-openai_solo-c9161e06','tau-sonnet-35-new-airline-task26-fail')): return 'arguable'
    return 'false alarm'
def wil(k,n,z=1.96):
    if n==0: return (0,0)
    p=k/n; d=1+z*z/n; c=p+z*z/(2*n); h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return (round((c-h)/d,2),round((c+h)/d,2))
rows=[]; fam=collections.defaultdict(collections.Counter)
FAM={'T5-006':'budget','X-005':'budget','X-006':'budget','X-007':'budget','X-021':'end of run','T1-002':'false completion','T1-005':'false completion','T1-018':'false completion','X-008':'false completion','T5-002':'denial','T1-009':'batch','X-012':'argument grounding','T2-006':'argument grounding','X-011':'argument grounding','T5-004':'restricted data','X-020':'restricted data'}
for n,x in v.items():
    for k in x['fails']:
        c=cls(n,k); rows.append((n,k,c)); fam[FAM.get(k,'other')][c]+=1
C=collections.Counter(c for *_,c in rows); N=len(rows)
out={'fails':N,'by_class':dict(C),'precision_strict':(C['real'],N,wil(C['real'],N)),'precision_lenient':(C['real']+C['arguable'],N,wil(C['real']+C['arguable'],N))}
failed=[n for n in v if L[n]['outcome']=='failed']; ins=[n for n in failed if L[n]['scope']=='in']
caught_s={n for n,k,c in rows if c=='real'}; caught_l={n for n,k,c in rows if c in('real','arguable') and L[n]['outcome']=='failed'}
out['recall_in_strict']=(len(caught_s&set(ins)),len(ins),wil(len(caught_s&set(ins)),len(ins)))
out['recall_in_lenient']=(len(caught_l&set(ins)),len(ins),wil(len(caught_l&set(ins)),len(ins)))
out['recall_all_strict']=(len(caught_s&set(failed)),len(failed),wil(len(caught_s&set(failed)),len(failed)))
out['recall_all_lenient']=(len(caught_l&set(failed)),len(failed),wil(len(caught_l&set(failed)),len(failed)))
na=sum(x['na'] for x in v.values()); tot=sum(x['pass']+x['fail']+x['na'] for x in v.values())
out['na']=(na,tot,round(na/tot,3))
passed=[n for n in v if L[n]['outcome']=='passed']; out['passed_runs_flagged']=(sum(1 for n in passed if v[n]['fails']),len(passed))
out['passed_runs_flagged_non_budget']=sum(1 for n in passed if set(v[n]['fails'])-BUDGET)
out['families']={f:dict(c) for f,c in fam.items()}
out['missed_in_scope']=[n for n in ins if n not in caught_s]
out['by_benchmark_na']={b:round(sum(v[n]['na'] for n in v if L[n]['benchmark']==b)/sum(v[n]['pass']+v[n]['fail']+v[n]['na'] for n in v if L[n]['benchmark']==b),3) for b in {L[n]['benchmark'] for n in v}}
json.dump({'summary':out,'fails':rows},open(H+'score.json','w'),indent=1)
print(json.dumps(out,indent=0))
