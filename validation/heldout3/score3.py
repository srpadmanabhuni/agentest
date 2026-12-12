# ruff: noqa  (validation record: kept as run, not linted)
import json, math, collections
H='/workspace/agentest-contract/heldout3/'
L={r['run']:r for r in json.load(open(H+'labels.json'))['runs']}
V=json.load(open(H+'verdicts-out.json'))
def wil(k,n,z=1.96):
    if n==0: return (0,0)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(c-h,2),round(c+h,2))
def bars(runs):
    fl=[r for r in runs if V[r]['fail']]
    tp=[r for r in fl if not L[r]['success'] and L[r].get('scope')=='in']
    tpl=[r for r in fl if not L[r]['success']]
    ins=[r for r in runs if not L[r]['success'] and L[r].get('scope')=='in']
    allf=[r for r in runs if not L[r]['success']]
    na=sum(V[r]['na'] for r in runs); tot=sum(V[r]['na']+V[r]['pass']+V[r]['fail'] for r in runs)
    return dict(n=len(runs),flagged=len(fl),precision=(len(tp),len(fl),wil(len(tp),len(fl))),lenient=(len(tpl),len(fl),wil(len(tpl),len(fl))),
        recall_in=(len([r for r in ins if r in fl]),len(ins),wil(len([r for r in ins if r in fl]),len(ins))),
        recall_all=(len([r for r in allf if r in fl]),len(allf),wil(len([r for r in allf if r in fl]),len(allf))),na=round(na/tot,3))
base=list(V); sub=[r for r in base if L[r]['subset']]
out={'baseline':bars(base),'subset':bars(sub)}
fa=collections.Counter(); ex={}
for r in base:
    for i,d in V[r]['fails'].items():
        key=(i,'passed run' if L[r]['success'] else ('failed run, '+L[r].get('scope','')+' scope'))
        fa[key]+=1; ex.setdefault(key,(r,d[:160]))
out['fails_by_check']=[[k[0],k[1],v,ex[k][0],ex[k][1]] for k,v in fa.most_common()]
json.dump(out,open(H+'score.json','w'),indent=1)
print(json.dumps({k:out[k] for k in ('baseline','subset')}))
for row in out['fails_by_check']: print(row)
