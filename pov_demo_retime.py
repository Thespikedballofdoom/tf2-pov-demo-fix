"""pov_demo_retime.py - repair uneven timing in a TF2 POV demo. Writes a new file; never changes the source.

  pip install numpy
  python pov_demo_retime.py input.dem output.dem START_TICK END_TICK [--raw]

Start about 1000 ticks before the part you want to record. The output still begins at the start of
the match, is repaired from START_TICK, and ends at END_TICK. --raw trims without repairing, for a
before/after comparison. Updated 29 December 2026. Recorded in TF2 with two
POV demos (demo protocol 3, network protocol 24, 66.67 tick)."""
import sys,struct,pathlib
import numpy as np
if len(sys.argv)<5:sys.exit(__doc__)
src,dst,LO,HI=sys.argv[1],pathlib.Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]);raw='--raw' in sys.argv
if dst.exists():sys.exit('Output already exists; choose a new name.')
data=open(src,'rb').read()
if data[:8]!=b'HL2DEMO\0' or struct.unpack_from('<ii',data,8)!=(3,24):sys.exit('Not a TF2 demo this script understands.')
if data[276:536].startswith(b'SourceTV'):sys.exit('This is a SourceTV demo; the repair is for POV demos.')
C=[];o=1072;play=False;end=0
while o<len(data):
 c=data[o];t=struct.unpack_from('<i',data,o+1)[0] if c!=7 else 0
 # setup entries before the sync marker (3) keep old, often huge, tick numbers: never range-check them
 if c==7 or (play and t>HI):break
 play=play or c==3
 if play:end=max(end,t)
 h=o+5+(84 if c in(1,2) else 4 if c==5 else 0)
 e=h if c==3 else h+4+struct.unpack_from('<i',data,h)[0]
 C.append([c,t,o,e]);o=e
out=[bytearray(data[a:b]) for _,_,a,b in C]
if not raw:
 P=[k for k,(c,t,*_) in enumerate(C) if c==2 and t>=LO]
 if len(P)<30:sys.exit(f'Only {len(P)} packets between ticks {LO} and {HI}. The last tick read was {end}; choose a range inside the demo.')
 seq=np.array([struct.unpack_from('<i',out[k],81)[0] for k in P]);old=np.array([C[k][1] for k in P])
 def net(k):
  d=out[k][93:102]
  v=int.from_bytes(d,'little');return (v>>6)&0xffffffff if len(d)==9 and v&63==3 else None
 st=[net(k) for k in P];have=[i for i,v in enumerate(st) if v is not None]
 srv=np.round(np.interp(np.arange(len(P)) if len(set(seq))<len(seq) else seq,[i if len(set(seq))<len(seq) else seq[i] for i in have],[st[i] for i in have])).astype(int)
 off=int(np.median(srv-old));new=np.maximum.accumulate(srv-off)
 sync=[c[0] for c in C].index(3);k0=max([c[1] for c in C[sync+1:P[0]]],default=0);new=np.maximum(new,k0) # never earlier than what precedes the range
 info=np.array([struct.unpack_from('<9f',out[k],9) for k in P],float)
 org,ang=info[:,:3],np.unwrap(info[:,3:],period=360,axis=0) # viewAngles + localViewAngles (first-person aim)
 # position belongs to the player's last acknowledged command (a repeated ack = repeated
 # position, a +2 ack = double step), so resample it over ack number on a slowly drifting offset
 ack=np.array([struct.unpack_from('<i',out[k],85)[0] for k in P],float)
 w=np.hanning(203)[1:-1];w/=w.sum();lag=new-ack
 lag=np.convolve(np.pad(lag,100,mode='edge'),w,mode='valid')
 want=np.maximum.accumulate(new-lag)
 g=np.r_[True,np.diff(ack)>0]
 rate=np.linalg.norm(np.diff(org[g],axis=0),axis=1)/np.diff(ack[g])
 cuts=ack[g][1:][rate>100] # teleports/respawns stay hard cuts
 seg,gseg=np.searchsorted(cuts,want,'right'),np.searchsorted(cuts,ack[g],'right')
 org2=org.copy()
 for q in np.unique(seg):
  m,h=seg==q,gseg==q
  if h.any():
   for d in range(3):org2[m,d]=np.interp(want[m],ack[g][h],org[g][h,d])
 # angles belong to the client frame: one sample per distinct original stamp
 u=np.r_[True,np.diff(old)>0]
 ang2=np.stack([np.interp(new,old[u],ang[u,a]) for a in range(6)],1)
 ang2=(ang2+180)%360-180
 for i,k in enumerate(P):
  struct.pack_into('<i',out[k],1,int(new[i]));struct.pack_into('<9f',out[k],9,*org2[i],*ang2[i])
 print('packets',len(P),'offset',off,'ack repeats',int((~g).sum()),'ack skips',int((np.diff(ack)>1).sum()),'teleports kept',len(cuts),'lag range',round(float(lag.min()),1),round(float(lag.max()),1))
 print('stamp shifts',dict(zip(*[x.tolist() for x in np.unique(new-old,return_counts=True)])))
 print('spacing before',dict(zip(*[x.tolist() for x in np.unique(np.diff(old),return_counts=True)])),'after',dict(zip(*[x.tolist() for x in np.unique(np.diff(new),return_counts=True)])))
 # Everything between packets (mostly the player's inputs, one per tick) keeps its own spacing, moved
 # with the packet before it and held between its neighbours. Demos with a low update rate have 3-4
 # inputs per packet; putting them all on the packet's tick would play them in bursts.
 j=-1;last=None
 for k in range(P[0],len(C)):
  c,t=C[k][:2]
  if j+1<len(P) and k==P[j+1]:j+=1;v=int(new[j]);shift=v-int(old[j])
  else:v=min(t+shift,int(new[j+1]) if j+1<len(P) else HI)
  last=v if last is None else max(v,last);struct.pack_into('<i',out[k],1,last)
with dst.open('wb') as f:
 f.write(data[:1072])
 for b in out:f.write(b)
 f.write(struct.pack('<Bi',7,HI+1))
print('wrote',dst.name,dst.stat().st_size)
