"""Rewrites a small 768-row network as a v5 file with zeros in every new row, to time the new inputs.

    python3 scripts/as_big.py SMALL.nnue BIG.nnue SAME-WEIGHTS-SMALL.nnue
Both outputs score every position alike."""
import sys
import numpy as np, struct
d=open(sys.argv[1],'rb').read(); h=struct.unpack('<I',d[8:12])[0]; k=d[12:44]; print(d[:8],h,set(k),list(d[44:52]))
l2=d[45]; assert d[:8]==b'SDNNUE05' and set(k)=={0} and d[47]==0
at=48; W=np.frombuffer(d,'<i2',768*h,at).reshape(768,h); at+=2*768*h; B=np.frombuffer(d,'<i2',h,at); at+=2*h
nb=16; w2=np.frombuffer(d,'i1',nb*h*l2,at).reshape(nb,h,l2); at+=nb*h*l2
def f(*s):
    global at; n=int(np.prod(s)); v=np.frombuffer(d,'<f4',n,at).reshape(s); at+=4*n; return v
b2=f(nb,l2); w3=f(nb,32,2*l2); b3=f(nb,32); w4=f(nb,2,32+2*l2); b4=f(nb,2); assert at==len(d),(at,len(d))
C=np.clip(np.round(W/8),-127,127); print('cut to a byte:',(C!=W).mean())
open(sys.argv[3],'wb').write(d[:48]+(C*8).astype('<i2').tobytes()+d[48+2*768*h:])
R=np.zeros((150210,h),'i1')
kings=[]
for s in range(64):
    kings.append(C[5*64+s])  # own king; the other king is row 11*64+s
for slot in range(32):
    ks=slot//4*8+slot%4
    for c in range(4):
        base=(slot*4+c)*11*64
        for p in range(11):
            if p==5: R[base+5*64:base+6*64]=C[11*64:12*64]; R[base+5*64+ks]=C[5*64+ks]
            elif p<5: R[base+p*64:base+p*64+64]=C[p*64:p*64+64]
            else: R[base+p*64:base+p*64+64]=C[p*64:p*64+64]
NB=32; m=[s%8+8*(s//8>0) for s in range(NB)]
W2=np.zeros((NB,2,h,16),'i1'); B2=np.zeros((NB,32),'<f4'); W3=np.zeros((NB,32,64),'<f4'); W4=np.zeros((NB,2,96),'<f4')
for s,o in enumerate(m):
    W2[s,0]=w2[o]; B2[s,:16]=b2[o]
    W3[s,:,:16]=w3[o,:,:16]; W3[s,:,32:48]=w3[o,:,16:]
    W4[s,:,:32]=w4[o,:,:32]; W4[s,:,32:48]=w4[o,:,32:48]; W4[s,:,64:80]=w4[o,:,48:]
out=b'SDNNUE20'+struct.pack('<II4B',h,150210,32,32,32,3)+B.astype('<i2').tobytes()+R.tobytes()+W2.tobytes()+B2.tobytes()+W3.tobytes()+b3[m].astype('<f4').tobytes()+W4.tobytes()+b4[m].astype('<f4').tobytes()
open(sys.argv[2],'wb').write(out); print(len(out)/1e6,'MB')
