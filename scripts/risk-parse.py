import numpy as np,sys
R=[];pos=-1
for l in open(sys.argv[1]):
    if l[0]=='P': pos=int(l[2:]); continue
    w=l.split()
    if w[0]!='A' or len(w)!=27: continue
    w[13]='1' if w[13]=='true' else '0'
    try: R.append([int(x) for x in w[1:]]+[pos])
    except ValueError: pass
a=np.array(R,dtype=np.int32); np.save(sys.argv[2],a); print(a.shape)
