"""Processor cycles a searched position for several networks (macOS): steadier than time on a busy machine.
Run in a folder with n-NAME.nnue files; edit W for the names."""
import subprocess,re,random
F=["r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8","r3r1k1/pp3pbp/1qp3p1/2B5/2BP2b1/Q1n2N2/P4PPP/3R1K1R b - - 0 17","2r2rk1/1b2bppp/p2ppn2/1p4B1/3NPP2/q1N2Q2/PPP3PP/1K1R3R w - - 0 16"]
E='target/release/stardust'; W=['plain','w1024','w768','c768','w512','c512']
def run(n,nodes):
    c=f"setoption name EvalFile value n-{n}.nnue\nsetoption name Hash value 16\n"
    p=subprocess.Popen(['/usr/bin/time','-l',E],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    p.stdin.write(c); tot=0
    for f in F:
        if nodes:
            p.stdin.write(f"ucinewgame\nposition fen {f}\ngo nodes {nodes}\n"); p.stdin.flush()
            for l in p.stdout:
                t=l.split()
                if 'nodes' in t: k=int(t[t.index('nodes')+1])
                if l.startswith('bestmove'): break
            tot+=nodes
    p.stdin.write('quit\n'); p.stdin.close(); p.stdout.read(); e=p.stderr.read(); p.wait()
    g=lambda s:int(re.search(r'(\d+)\s+'+s,e).group(1)); return g('cycles elapsed'),g('instructions retired'),tot
R={}
for r in range(8):
    for n in random.sample(W,len(W)):
        a=run(n,150000); b=run(n,0); R.setdefault(n,[]).append(((a[0]-b[0])/a[2],(a[1]-b[1])/a[2]))
b0=min(x[0] for x in R['plain']); i0=min(x[1] for x in R['plain'])
for n in W:
    v=sorted(x[0] for x in R[n]); i=min(x[1] for x in R[n]); print(f"{n:6} cycles a node: best {v[0]:.0f} median {v[4]:.0f}  {v[0]/b0-1:+.1%}   instructions {i:.0f} {i/i0-1:+.1%}")
