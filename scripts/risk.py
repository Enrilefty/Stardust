import numpy as np,sys
a=np.load(sys.argv[1]).astype(np.float64)
N='d idx quiet hist margin unc impr cut killer check tt ttcap see path onpath parent ply code now r a b n1 n2 every static pos'.split()
c={k:a[:,i] for i,k in enumerate(N)}
keep=(c['code']==0)&(c['d']>=3)
c={k:v[keep] for k,v in c.items()}
q=c['quiet']; h=np.clip(c['hist'],-12000,12000)/4000; m=np.clip(c['margin'],-300,150)/100
X={'one':np.ones(len(q)),'ln depth':np.log(c['d']),'ln place':np.log(c['idx']),'history up':q*np.maximum(h,0),'history down':q*np.maximum(-h,0),
 'capture history':(1-q)*h,'below alpha':np.maximum(-m,0),'above alpha':np.maximum(m,0),'improving':c['impr'],'cut node':c['cut'],'killer':c['killer'],
 'gives check':c['check'],'has tt move':c['tt'],'tt capture':c['ttcap'],'loses material':1-c['see'],'capture':1-q,'parent reduced':(c['parent']>0)*1.,'parent plies':np.minimum(c['parent'],5),
 'path plies above':np.minimum(c['path']-c['parent'],8),'uncertainty':np.log1p(c['unc'])}
names=list(X); M=np.stack([X[n] for n in names],1); y=c['b']; test=(c['pos']%4==0); tr=~test
def fit(cols,y,tr):
    A=M[:,cols]; w=np.zeros(len(cols))
    for _ in range(12):
        p=1/(1+np.exp(-A[tr]@w)); g=A[tr].T@(y[tr]-p)-0.5*w; H=(A[tr]*(p*(1-p))[:,None]).T@A[tr]+0.5*np.eye(len(cols)); w+=np.linalg.solve(H,g)
    return w
def ll(p,y): p=np.clip(p,1e-7,1-1e-7); return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
def auc(s,y):
    o=np.argsort(s,kind='stable'); s2=s[o]; u,inv,cnt=np.unique(s2,return_inverse=True,return_counts=True); r=(np.cumsum(cnt)-(cnt-1)/2)[inv]; yy=y[o]; n=yy.sum(); return (r[yy==1].sum()-n*(n+1)/2)/(n*(len(y)-n))
allc=list(range(len(names))); w=fit(allc,y,tr); p=1/(1+np.exp(-M@w)); base=ll(p[test],y[test])
A=M[tr]; pt=p[tr]; se=np.sqrt(np.diag(np.linalg.inv((A*(pt*(1-pt))[:,None]).T@A)))
print('trials',len(y),'share that matter %.2f%%'%(100*y.mean()),'positions held out',len(set(c['pos'][test])))
print(f"held out: log loss {base:.5f} (constant {ll(np.full(test.sum(),y[tr].mean()),y[test]):.5f}); AUC risk {auc(p[test],y[test]):.4f}, today's reduction {auc(-c['now'][test],y[test]):.4f}")
print(f"{'signal':18}{'weight':>8}{'± ':>7}  loss when left out")
for i,n in enumerate(names):
    if i==0: print(f'{n:18}{w[i]:8.3f}'); continue
    k=[j for j in allc if j!=i]; v=fit(k,y,tr); print(f'{n:18}{w[i]:8.3f}{1.96*se[i]:7.3f}  {1e5*(ll(1/(1+np.exp(-M[test][:,k]@v)),y[test])-base):+7.1f}e-5')
print('calibration held out (predicted -> seen)')
pt=p[test]; yt=y[test]; qs=np.quantile(pt,np.linspace(0,1,11))
for lo,hi in zip(qs[:-1],qs[1:]):
    k=(pt>=lo)&(pt<=hi); print(f'  {100*pt[k].mean():6.3f}% -> {100*yt[k].mean():6.3f}%   today reduces {c["now"][test][k].mean():.2f}')
# how often a reduced search misses, by plies; and its cost
Y=(y==1)
for lo,hi in ((3,6),(7,9),(10,14)):
    k=(c['d']>=lo)&(c['d']<=hi)
    print((lo,hi),'miss',[round(1-c['a'][k&Y&(c['r']==r)].mean(),2) for r in range(1,min(lo+3,9))],'work',[round(c['n1'][k&(c['r']==r)].mean()/c['n2'][k&(c['r']==0)].mean(),2) if (k&(c['r']==r)).sum() else 0 for r in range(0,min(lo+3,9))], 'nodes full', round((c['n1'][k&(c['r']==0)]).mean()))
np.save('w.npy',w)
s=M@w; L=np.log1p(np.exp(-s)); W=c['every']
print('dials: per depth: mean today, mean -lnP, sd today, sd -lnP')
D=[];
for d in range(3,15):
    k=c['d']==d; v=np.minimum(L[k],14); print(d,k.sum(),round(c['now'][k].mean(),2),round(v.mean(),2),round(c['now'][k].std(),2),round(v.std(),2)); D.append((d,c['now'][k].mean(),v.mean(),c['now'][k].std(),v.std()))
D=np.array(D)
for C in (0.4,0.6,0.8,1.0):
    y2=D[:,1]-C*D[:,2]; B=np.polyfit(np.log(D[:,0]),y2,1); print('C',C,'r = %.2f + %.2f ln d + C*(-lnP)'%(B[1],B[0]))
print('weights',','.join(f'{x:.3f}' for x in w))
