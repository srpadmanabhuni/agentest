# ruff: noqa  (validation record: kept as run, not linted)
# Held-out validation 4: score (run once, after verdicts.json exists)
import json, math, collections
from pathlib import Path
H=Path('/workspace/agentest-validation-13dec')
L={r['run']:r for r in json.load(open(H/'labels.json'))['runs']}
V=json.load(open(H/'verdicts.json'))
BUDGET={'T5-006','X-005','X-006','X-007'}
def wil(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(max(0,c-h),2),round(min(1,c+h),2)]
def fails(r,mode,excl=()):
    out=set()
    for tag in (('default',) if mode=='default' else ('default','optin')):
        v=V[r].get(tag,{})
        if 'error' in v: continue
        out|={i for i,x in v.items() if x['status']=='fail' and i not in excl}
    return out
def na(runs,mode):
    n=t=0
    for r in runs:
        seen={}
        for tag in (('default',) if mode=='default' else ('default','optin')):
            v=V[r].get(tag,{})
            if 'error' in v: continue
            for i,x in v.items(): seen[i]=x['status']
        n+=sum(s=='n/a' for s in seen.values()); t+=len(seen)
    return round(n/t,3) if t else None
def bars(runs,mode='default',excl=()):
    fl=[r for r in runs if fails(r,mode,excl)]
    failed=[r for r in runs if L[r]['outcome']=='failed']; ins=[r for r in failed if L[r]['scope']=='in']
    tp=[r for r in fl if r in ins]; tpl=[r for r in fl if r in failed]
    ri=[r for r in ins if r in fl]; ra=[r for r in failed if r in fl]
    f=lambda k,n:{'k':k,'n':n,'p':round(k/n,2) if n else None,'ci':wil(k,n)}
    return {'runs':len(runs),'passed':len(runs)-len(failed),'failed':len(failed),'in_scope':len(ins),'flagged':len(fl),
      'flagged_passed':len([r for r in fl if L[r]['outcome']=='passed']),
      'precision_strict':f(len(tp),len(fl)),'precision_lenient':f(len(tpl),len(fl)),'recall_in_scope':f(len(ri),len(ins)),'recall_overall':f(len(ra),len(failed)),'na':na(runs,mode)}
allr=list(V); srcs=sorted({L[r]['source'] for r in allr})
out={'errors':{r:{k:v for k,v in V[r].items() if 'error' in v} for r in allr if any('error' in V[r][k] for k in V[r])}}
for mode,excl,key in (('default',(),'default'),('default',BUDGET,'default_no_budget'),('optin',(),'default_plus_optin')):
    out[key]={'overall':bars(allr,mode,excl), **{s:bars([r for r in allr if L[r]['source']==s],mode,excl) for s in srcs}}
fb=collections.Counter(); ex=collections.defaultdict(list)
for r in allr:
    cls='passed' if L[r]['outcome']=='passed' else 'failed-'+L[r]['scope']
    for tag in ('default','optin'):
        v=V[r].get(tag,{})
        if 'error' in v: continue
        for i,x in v.items():
            if x['status']=='fail' and not (tag=='optin' and i in V[r].get('default',{})):
                fb[(tag,i,cls)]+=1; ex[(tag,i,cls)].append((r,x['detail'][:200]))
out['fails_by_check']=[[k[0],k[1],k[2],n,ex[k][:3]] for k,n in sorted(fb.items(),key=lambda kv:-kv[1])]
json.dump(out,open(H/'score.json','w'),indent=1)
def line(b): return f"runs {b['runs']} fail {b['failed']} in {b['in_scope']} flagged {b['flagged']} (passed {b['flagged_passed']}) P {b['precision_strict']['k']}/{b['precision_strict']['n']}={b['precision_strict']['p']} {b['precision_strict']['ci']} Plen {b['precision_lenient']['p']} Rin {b['recall_in_scope']['k']}/{b['recall_in_scope']['n']}={b['recall_in_scope']['p']} {b['recall_in_scope']['ci']} Rall {b['recall_overall']['k']}/{b['recall_overall']['n']}={b['recall_overall']['p']} na {b['na']}"
for key in ('default','default_no_budget','default_plus_optin'):
    print('##',key)
    for s,b in out[key].items(): print('  ',s[:30].ljust(30),line(b))
print('errors',len(out['errors']))
for row in out['fails_by_check']: print(row[0],row[1],row[2],row[3],'|',row[4][0][0][:45],'|',row[4][0][1][:150])
