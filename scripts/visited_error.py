"""Error of networks on positions sampled inside searches (RESEARCH-V4.md).

    python3 scripts/visited_error.py ENGINE SAMPLE.txt REFERENCE.nnue NET.nnue...

SAMPLE.txt holds one `m fen` (main search) or `q fen` (quiescence) a line. The reference scores each with 40,000 nodes."""
import sys
import subprocess, random, numpy as np
engine, sample, reference, *nets = sys.argv[1:]
N={n.split('/')[-1][:-5]: n for n in nets}; N['reference']=reference
pos=[l.strip().split(' ',1) for l in open(sample) if l.strip()]
def static(n):
    o=subprocess.run([engine,'nnue-eval','--net',N[n]],input='\n'.join(f for _,f in pos)+'\n',capture_output=True,text=True).stdout.split('\n')
    return np.array([list(map(int,l.split())) for l in o if l])
def deep(n):
    p=subprocess.Popen(['nice',engine],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); w=lambda s:(p.stdin.write(s+'\n'),p.stdin.flush())
    w(f'setoption name EvalFile value {N[n]}'); out=[]
    for _,f in pos:
        w('ucinewgame'); w('position fen '+f); w('go nodes 40000'); s=None
        for l in p.stdout:
            t=l.split()
            if 'score' in t: i=t.index('score'); s=int(t[i+2]) if t[i+1]=='cp' else 99999
            if l.startswith('bestmove'): break
        out.append(99999 if s is None else s)
    w('quit'); return np.array(out)
S={n:static(n) for n in N}; D={'reference':deep('reference')}
kind=np.array([k for k,_ in pos]); w=lambda x:np.tanh(np.clip(x,-3000,3000)/800)
ok=np.all([abs(d)<3000 for d in D.values()],0); print(len(pos),ok.sum())
rk=lambda v:np.argsort(np.argsort(v))
for r in D:
    for g,p in(('main',ok&(kind=='m')),('quiescence',ok&(kind=='q'))):
        print(f'ref {r:6}{g:11}{p.sum():5}  '+'  '.join(f"{n}: err {1e4*((w(S[n][:,0])-w(D[r]))[p]**2).mean():.0f} med {np.median(abs(S[n][:,0]-D[r])[p]):.0f} bias {np.mean((S[n][:,0]-D[r])[p]):+.0f} rank {np.corrcoef(rk(S[n][:,0][p]),rk(D[r][p]))[0,1]:.3f}" for n in N))
