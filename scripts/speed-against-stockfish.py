import subprocess,re,random
F=["r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8","r3r1k1/pp3pbp/1qp3p1/2B5/2BP2b1/Q1n2N2/P4PPP/3R1K1R b - - 0 17","2r2rk1/1b2bppp/p2ppn2/1p4B1/3NPP2/q1N2Q2/PPP3PP/1K1R3R w - - 0 16","8/5pk1/3p2p1/2pP4/2P1rP2/6P1/3R2K1/8 w - - 0 40"]
S='target/release/stardust'
V={'stockfish':('stockfish',None),'plain':(S,'plain'),'w1024':(S,'w1024'),'w1024-32-4':(S,'w1024-32-4'),'w2048-32-0':(S,'w2048-32-0'),'w2048-32-4':(S,'w2048-32-4')}
def run(e,net,n):
    p=subprocess.Popen(['/usr/bin/time','-l',e],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    p.stdin.write((f"setoption name EvalFile value n-{net}.nnue\n" if net else "")+"setoption name Threads value 1\nsetoption name Hash value 16\nisready\n"); tot=0
    for f in F:
        if n:
            p.stdin.write(f"ucinewgame\nposition fen {f}\ngo nodes {n}\n"); p.stdin.flush(); k=0
            for l in p.stdout:
                t=l.split()
                if 'nodes' in t and l.startswith('info'): k=int(t[t.index('nodes')+1])
                if l.startswith('bestmove'): break
            tot+=max(k,n) if net else max(k,n)
    p.stdin.write('quit\n'); p.stdin.close(); p.stdout.read(); e=p.stderr.read(); p.wait()
    g=lambda s:int(re.search(r'(\d+)\s+'+s,e).group(1)); return g('cycles elapsed'),g('instructions retired'),tot
R={}
for r in range(5):
    for k in random.sample(list(V),len(V)):
        a=run(*V[k],200000); b=run(*V[k],0); R.setdefault(k,[]).append(((a[0]-b[0])/a[2],(a[1]-b[1])/a[2]))
s=min(x[0] for x in R['stockfish'])
for k in V: c=min(x[0] for x in R[k]); print(f"{k:10} {c:6.0f} cycles a position  {s/c:.2f}x Stockfish's speed   {min(x[1] for x in R[k]):.0f} instructions")
