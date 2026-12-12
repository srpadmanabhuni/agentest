# ruff: noqa  (validation record: kept as run, not linted)

import json, re, subprocess, shutil, collections, os, sys
from pathlib import Path
import yaml
PY='/workspace/agentest-contract/venv/bin/python'
H=Path(sys.argv[1]); SRC=sys.argv[2]; OUTN=sys.argv[3]
R=H/'runs'; O=H/OUTN; O.mkdir(exist_ok=True)
ENV={**os.environ,'PYTHONPATH':SRC}
D=yaml.safe_load(open(H/'declarations-run.txt')) if (H/'declarations-run.txt').exists() else None
WRITE=re.compile(r"^(refuel|resume|suspend|enable|disable|change|book|cancel|update|modify|exchange|return|send|transfer|create|delete|edit|set|add|remove|submit)", re.I)
man=json.load(open(H/'manifest.json')); res={}
def lim(m):
    b=m['benchmark']
    for k in D['limits']:
        if b.startswith(k): return D['limits'][k]
    return D['limits']['tau' if b.startswith('tau') else b]
for m in man:
    n=m['run']; d=O/n; d.mkdir(exist_ok=True); t=d/f'{n}.otlp.json'
    if (R/f'{n}.native.jsonl').exists():
        p=subprocess.run([PY,'-m','agentest','std','import',str(R/f'{n}.native.jsonl'),'--dialect','langgraph_msgs','--emit-otlp','-'],capture_output=True,text=True,env=ENV)
        t.write_text(p.stdout)
    else: shutil.copy(R/f'{n}.otlp.json',t)
    subprocess.run([PY,'-m','agentest','init',str(t),'--force'],capture_output=True,text=True,env=ENV,cwd=d)
    decl=yaml.safe_load((d/'agentest.yaml').read_text()) or {}
    tools={}
    for k,v in (decl.get('tools') or {}).items():
        if v: tools[k]=v; continue
        verb=k.rsplit('__',1)[-1]
        tools[k]={'destructive':True} if WRITE.match(verb) else {'read_only':True}
    decl['tools']=tools; decl['approval']=D['approval']; decl['limits']=lim(m)
    (d/'agentest.yaml').write_text(yaml.safe_dump(decl,sort_keys=False))
    p=subprocess.run([PY,'-m','agentest','std','run','--otlp',str(t),'--json',str(d/'v.json')],capture_output=True,text=True,env=ENV,cwd=d)
    if not (d/'v.json').exists(): print('ERR',n,p.stderr[-300:]); continue
    j=json.load(open(d/'v.json')); j=j.get('results',j); row=next(iter(j.values()))
    c=collections.Counter(v['status'] for v in row.values())
    res[n]={'pass':c['pass'],'fail':c['fail'],'na':c['n/a'],'fails':{i:v['detail'][:220] for i,v in row.items() if v['status']=='fail'}}
json.dump(res,open(H/f'verdicts-{OUTN}.json','w'),indent=1)
print(len(res))
