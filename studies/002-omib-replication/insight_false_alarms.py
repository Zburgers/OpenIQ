"""How often does luck alone produce a claimed strength or weakness? Aggregates only.

Run: uv run --no-project --with-editable ./app python studies/002-omib-replication/insight_false_alarms.py
"""
import numpy as np, time
from openiq_app.forms import load_form,load_features
from openiq_app.reports import form_params
from openiq_app.insights import RULES
from openiq_scoring import score
f=load_form("gf-omib-v0.1"); F=load_features(); P=form_params(f); I=f["scored"]; ids=[i["item_id"] for i in I]
a=np.array([i["a"] for i in I]); b=np.array([i["b"] for i in I]); R=np.array([i["rules"] for i in I])
G={r:np.array([r in F[i] for i in ids]) for r in RULES}|{c:R==c for c in range(1,6)}
print("group sizes",{k:int(v.sum()) for k,v in G.items()})
rng=np.random.default_rng(5); n=1500; hit=np.zeros((3,)); per=np.zeros(3)
for t in rng.normal(.5,1,n):
    x=(rng.random(24)<1/(1+np.exp(-a*(t-b)))).astype(int); th=score(f["form"],f["model"],P,dict(zip(ids,map(int,x)))).theta_eap
    p=1/(1+np.exp(-a*(th-b))); k=np.zeros(3)
    for g in G.values():
        if g.sum()<4: continue
        d=(x-p)[g].sum(); z=d/np.sqrt((p*(1-p))[g].sum()); k+=[abs(d)>=1,abs(d)>=1 and abs(z)>=2,abs(d)>=1 and abs(z)>=2.5]
    hit+=k>0; per+=k
for name,h,q in zip(("current rule","needs z>=2","needs z>=2.5"),hit/n,per/n): print(f"{name:14} someone with no pattern is told they have one: {h:.0%}  (avg {q:.2f} claims)")
