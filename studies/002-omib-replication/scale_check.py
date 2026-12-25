# Does theta ~ N(0,1) with P = logistic(D*a*(theta-b)) reproduce OMIB's published item means? Aggregates only.
import sys,openpyxl,numpy as np
rows=[r for r in openpyxl.load_workbook(sys.argv[1],data_only=True).active.iter_rows(min_row=2,values_only=True) if isinstance(r[12],(int,float))]
S,m,b,a=(np.array([float(r[i]) for r in rows]) for i in (0,9,11,12))
t=np.linspace(-6,6,601); w=np.exp(-t*t/2); w/=w.sum()
def implied(D,mu=0.,sd=1.): return ((1/(1+np.exp(-D*a[:,None]*(mu+sd*t-b[:,None]))))*w).sum(1)
print("items",len(rows),"published mean of item means %.3f"%m.mean())
for D in (1.0,1.702):
    p=implied(D); print("D=%.3f implied mean %.3f  RMSE %.3f  r %.4f  bias %.3f"%(D,p.mean(),np.sqrt(((p-m)**2).mean()),np.corrcoef(p,m)[0,1],(p-m).mean()))
best=min(((np.sqrt(((implied(D,mu,sd)-m)**2).mean()),D,mu,sd) for D in (1.,1.702) for mu in np.arange(-.5,.51,.05) for sd in np.arange(.6,1.41,.1)))
print("best fit: rmse %.4f D=%.3f mu=%.2f sd=%.1f"%best)
print("per set best mu at D=1, sd=1:",[round(float(min(np.arange(-.6,.61,.05),key=lambda u:((implied(1.,u)-m)[S==s]**2).mean())),2) for s in range(1,11)])
