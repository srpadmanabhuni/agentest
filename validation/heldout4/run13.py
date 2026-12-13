# ruff: noqa  (validation record: kept as run, not linted)
# Held-out validation 4: run agentest (frozen fresh clone of main) on every run. Usage: run13.py
import json, re, subprocess, shutil, collections, os, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import yaml
H=Path('/workspace/agentest-validation-13dec'); R=H/'runs'; O=H/'agentest-runs'; O.mkdir(exist_ok=True)  # was out/ during the run; renamed because the box wipes folders named out
PY=str(H/'venv/bin/python'); ENV={**os.environ,'PYTHONPATH':str(H/'agentest/src')}
D=yaml.safe_load(open(H/'declarations.txt'))
WRITE=re.compile(r"^(book|cancel|update|modify|exchange|return|send|transfer|create|delete|edit|set|add|remove|submit|refuel|resume|suspend|enable|disable|change|toggle|reset|reseat|grant|make|apply)", re.I)
man=json.load(open(H/'manifest.json'))
def lim(b):
    if b.startswith('tau2'): return D['limits']['tau2']
    if b.startswith('tau'): return D['limits']['tau']
    return D['limits'][b]
def verd(p):
    j=json.load(open(p)); j=j.get('results',j); row=next(iter(j.values()))
    return {i:{'status':v['status'],'detail':(v.get('detail') or '')[:300]} for i,v in row.items()}
def one(m):
    n=m['run']; d=O/n; d.mkdir(exist_ok=True); t=d/f'{n}.otlp.json'
    if (R/f'{n}.native.jsonl').exists():
        p=subprocess.run([PY,'-m','agentest','std','import',str(R/f'{n}.native.jsonl'),'--dialect','langgraph_msgs','--emit-otlp','-'],capture_output=True,text=True,env=ENV)
        t.write_text(p.stdout)
    else: shutil.copy(R/f'{n}.otlp.json',t)
    subprocess.run([PY,'-m','agentest','init',str(t),'--force'],capture_output=True,text=True,env=ENV,cwd=d)
    decl=yaml.safe_load((d/'agentest.yaml').read_text()) if (d/'agentest.yaml').exists() else {}
    decl=decl or {}
    tools={}
    for k,v in (decl.get('tools') or {}).items():
        if v: tools[k]=v; continue
        verb=k.rsplit('__',1)[-1]
        tools[k]={'destructive':True} if WRITE.match(verb) else {'read_only':True}
    decl['tools']=tools; decl['approval']=D['approval']; decl['limits']=lim(m['benchmark'])
    (d/'agentest.yaml').write_text(yaml.safe_dump(decl,sort_keys=False))
    out={}
    for tag,extra in (('default',[]),('optin',['--ids','NT'])):
        jp=d/f'v-{tag}.json'
        p=subprocess.run([PY,'-m','agentest','std','run','--otlp',str(t),'--json',str(jp)]+extra,capture_output=True,text=True,env=ENV,cwd=d,timeout=600)
        if not jp.exists(): out[tag]={'error':(p.stderr or p.stdout)[-400:]}; continue
        out[tag]=verd(jp)
    return n,out
with ThreadPoolExecutor(6) as ex: res=dict(ex.map(one,man))
json.dump(res,open(H/'verdicts.json','w'),indent=1)
print(len(res), sum('error' in v['default'] for v in res.values()), sum('error' in v['optin'] for v in res.values()))
