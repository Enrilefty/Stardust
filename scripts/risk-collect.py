# Collects randomised reduction trials: an engine built with scripts/risk-trials.patch writes one line a trial.
# risk-collect.py ENGINE OUT POSITIONS NODES SEED, with FENs in all.fens. Then risk-parse.py OUT OUT.npy, risk.py OUT.npy.
import subprocess,os,random,sys
eng,out,n,nodes,seed=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4],int(sys.argv[5])
F=[l.strip() for l in open('all.fens') if l.strip()]; random.Random(seed).shuffle(F)
F=[f for f in F if sum(c.isalpha() for c in f.split()[0])>=8][:n]
e=open(out,'w')
p=subprocess.Popen(['nice',eng],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=e,text=True,bufsize=1,env={**os.environ,'AUD':'1'})
p.stdin.write('setoption name Hash value 32\n')
for i,f in enumerate(F):
    e.write(f'P {i}\n'); e.flush()
    p.stdin.write(f'ucinewgame\nposition fen {f}\ngo nodes {nodes}\n')
    while True:
        l=p.stdout.readline()
        if l.startswith('bestmove') or not l: break
p.stdin.write('quit\n'); p.stdin.close(); p.wait()
