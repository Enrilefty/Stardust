import numpy as np,sys
a=np.load(sys.argv[1]).astype(np.float64)
N='d idx quiet hist margin unc impr cut killer check tt ttcap see path onpath parent ply code now r a b n1 n2 every static pos'.split()
c={k:a[:,i] for i,k in enumerate(N)}
W=c['every']
def rate(m,x='b'): return 100*np.average(c[x][m],weights=W[m]) if m.sum()>50 else float('nan')
miss=(c['b']==1)&(c['a']==0)
print('trials',len(a),'positions',len(set(c['pos'])))
print('\nChance the full search beats alpha, by what our rules would do (kind) and depth')
D=[(2,3),(4,6),(7,9),(10,14)]
for k,n in enumerate(['kept','count','futility','history','exchange']):
    print(f'{n:10}',' '.join(f"{rate((c['code']==k)&(c['d']>=lo)&(c['d']<=hi)):6.2f}%({int(((c['code']==k)&(c['d']>=lo)&(c['d']<=hi)).sum())})" for lo,hi in D))
def table(name,edges,extra=None,kind=0):
    print('\n'+name)
    for lo,hi in zip(edges[:-1],edges[1:]):
        m=(c[name]>=lo)&(c[name]<hi)&(c['code']==kind)
        if extra is not None: m&=extra
        print(f'  {lo:>7}..{hi:<7}',' '.join(f"{rate(m&(c['d']>=l)&(c['d']<=h)):6.2f}%({int((m&(c['d']>=l)&(c['d']<=h)).sum())})" for l,h in D))
table('margin',[-9999,-300,-150,-75,-30,0,30,75,150,9999])
table('hist',[-99999,-8000,-4000,-1500,0,1500,4000,8000,99999],c['quiet']==1)
table('idx',[1,2,3,5,8,12,20,99])
near=abs(c['margin'])<60
table('unc',[0,15,30,50,90,401],near)
table('path',[0,1,2,3,5,8,13,99]); table('onpath',[0,1,2,3,4,6,20]); table('parent',[0,1,2,3,4,20])
for k in ('impr','cut','killer','check','tt','ttcap','see','quiet'): table(k,[0,1,2])
print('\nMissed when reduced by r plies, share of trials where the full search beats alpha')
for lo,hi in D[1:]:
    m0=(c['d']>=lo)&(c['d']<=hi)&(c['b']==1)
    print((lo,hi),' '.join(f"r{r}:{100*np.average(1-c['a'][m0&(c['r']==r)],weights=W[m0&(c['r']==r)]):.0f}%({int((m0&(c['r']==r)).sum())})" for r in range(0,min(hi,12))if (m0&(c['r']==r)).sum()>30))
