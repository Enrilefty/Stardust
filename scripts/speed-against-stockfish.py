import subprocess,re,random,sys
exec(open('sfd.py').read().split('V={')[0])
V={'stockfish':('stockfish',None),'plain':(S,'plain'),**{k:(S,k) for k in 'p2048 p4096 p4096p2 p8192 p8192p2 p10240 p10240p2 p16384p2'.split()}}
exec('def run'+open('sfd.py').read().split('def run')[1].split('R={}')[0])
N=100000; R={}; T={}
for r in range(int(sys.argv[1])):
    for k in random.sample(list(V),len(V)):
        a=run(*V[k],N); b=run(*V[k],0); R.setdefault(k,[]).append(((a[0]-b[0])/a[2],(a[1]-b[1])/a[2])); T[k]=a[2]
s=min(x[0] for x in R['stockfish'])
for k in V: c=min(x[0] for x in R[k]); print(f"{k:12} {c:6.0f} cycles a node  {s/c:.2f}x Stockfish's speed  {min(x[1] for x in R[k]):.0f} instructions  {T[k]} nodes")
