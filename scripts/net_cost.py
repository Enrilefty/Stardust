"""Times the same searches with several networks, best of three.

    python3 scripts/net_cost.py NODES FENS ENGINE[,ENGINE] NAME=FILE [NAME=FILE ...]"""
import subprocess,os,sys,time,re
fens=[l.strip() for l in open(sys.argv[2])][:40]; N=int(sys.argv[1]); B=sys.argv[3].split(','); nets=dict(a.split('=') for a in sys.argv[4:]); best={}; seen={}
for rep in range(3):
    for b in B:
      for net,path in nets.items():
        p=subprocess.Popen([b],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        def say(x): p.stdin.write(x+'\n'); p.stdin.flush()
        def till(k):
            last=''
            while True:
                l=p.stdout.readline()
                if l=='' : raise SystemExit('engine stopped')
                if 'made for other' in l or 'unsupported' in l or 'wrong length' in l: raise SystemExit(l)
                if l.startswith('info') and ' nodes ' in l: last=l
                if l.startswith(k): return last,l
        say('setoption name EvalFile value '+os.path.abspath(path)); say('setoption name Hash value 64'); say('isready'); till('readyok')
        for i,f in enumerate(fens):
            say('ucinewgame'); say('isready'); till('readyok'); say('position fen '+f); a=time.time(); say(f'go nodes {N}')
            last,mv=till('bestmove'); k=(b,net,i); best[k]=min(best.get(k,9e9),time.time()-a)
            seen[k]=(re.search(r' nodes (\d+)',last)[1],mv.split()[1],re.search(r' depth (\d+)',last)[1])
        say('quit'); p.wait()
base=None
for b in B:
  for net in nets:
    t=sum(best[b,net,i] for i in range(len(fens))); base=base or t; r=[seen[b,net,i] for i in range(len(fens))]
    same=sum(x==seen[B[0],list(nets)[0],i] for i,x in enumerate(r))
    print(f'{b} {net}: {t:.2f} s, {sum(int(x[0]) for x in r)/t/1e6:.3f} M/s, x{t/base:.3f}, same search {same}/{len(fens)}')
