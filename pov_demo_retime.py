"""pov_demo_retime.py - repair uneven timing in a TF2 POV demo. Writes a new file; never changes the source.

  pip install numpy
  python pov_demo_retime.py input.dem output.dem START_TICK END_TICK [--raw]

Start about 1000 ticks before the part you want to record. The output still begins at the start of
the match, is repaired from START_TICK, and ends at END_TICK. --raw trims without repairing, for a
before/after comparison. Updated 29 December 2026. For demo protocol 3, network protocol 24,
66.67 tick."""
import sys,struct,pathlib
import numpy as np
if len(sys.argv)<5:sys.exit(__doc__)
src,dst,LO,HI=sys.argv[1],pathlib.Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]);raw='--raw' in sys.argv
if dst.exists():sys.exit('Output already exists; choose a new name.')
data=open(src,'rb').read()
if data[:8]!=b'HL2DEMO\0' or struct.unpack_from('<ii',data,8)!=(3,24):sys.exit('Not a TF2 demo this script understands.')
if data[276:536].startswith(b'SourceTV'):sys.exit('This is a SourceTV demo; the repair is for POV demos.')

# --- read the demo: C holds [type, tick, start, end] for every entry (2 = packet, 5 = player input) ---
C=[];o=1072;play=False;end=0;sync=None
while o<len(data):
 try:
  c=data[o];t=struct.unpack_from('<i',data,o+1)[0] if c!=7 else 0
  # setup entries before the sync marker (3) keep old, often huge, tick numbers: never range-check them
  if c==7 or (play and t>HI):break
  h=o+5+(84 if c in(1,2) else 4 if c==5 else 0)
  e=h if c==3 else h+4+struct.unpack_from('<i',data,h)[0]
 except struct.error:break
 if e>len(data):break # cut off mid-entry, for example by a crash
 if c==3 and not play:play=True;sync=len(C)
 if play:end=max(end,t)
 C.append([c,t,o,e]);o=e
if sync is None:sys.exit('This demo has no gameplay in it.')
HI=min(HI,end)
out=[bytearray(data[a:b]) for _,_,a,b in C];order=range(len(C))

def smooth(x): # slow drift only, about 3 seconds wide
 w=np.hanning(203)[1:-1];return np.convolve(np.pad(x,100,mode='edge'),w/w.sum(),mode='valid')
def usercmd(k): # command number and aim from a stored input
 v=int.from_bytes(out[k][13:],'little');p=0
 def g(n):
  nonlocal p
  x=(v>>p)&((1<<n)-1);p+=n;return x
 num=g(32) if g(1) else None
 if g(1):g(32)
 return num,[struct.unpack('<f',struct.pack('<I',g(32)))[0] if g(1) else 0. for _ in range(3)]

if not raw:
 P=[k for k,(c,t,*_) in enumerate(C) if c==2 and k>sync and t>=LO]
 if len(P)<30:sys.exit(f'Only {len(P)} packets between ticks {LO} and {HI}. The last tick read was {end}; choose a range inside the demo.')
 old=np.array([C[k][1] for k in P])

 # --- even clock: the server tick stored inside each packet ---
 def net(k):
  d=out[k][93:102]
  v=int.from_bytes(d,'little');return (v>>6)&0xffffffff if len(d)==9 and v&63==3 else None
 st=[(i,v) for i,v in enumerate(map(net,P)) if v is not None]
 if len(st)<len(P)/2:sys.exit('Could not read the server clock in this demo, so it cannot be repaired.')
 bad=[j for j in range(1,len(st)-1) if st[j-1][1]<=st[j+1][1] and not st[j-1][1]<=st[j][1]<=st[j+1][1]]
 if bad:print('note: ignored',len(bad),'corrupt server clock value(s)');st=[x for j,x in enumerate(st) if j not in set(bad)]
 si,sv=np.array(st).T
 jump=np.diff(sv)-np.diff(old[si]);j=np.flatnonzero((np.diff(sv)<0)|(abs(jump)>300))
 if len(j):sys.exit(f'The server clock restarts or jumps at about tick {old[si[j[0]+1]]}. Repair the parts before and after it separately.')
 srv=np.round(np.interp(np.arange(len(P)),si,sv)).astype(int)
 off=int(np.median(srv-old));floor=max([c[1] for c in C[sync+1:P[0]]],default=0) # never earlier than what precedes the range
 new=np.maximum(np.maximum.accumulate(srv-off),floor)

 info=np.array([struct.unpack_from('<9f',out[k],9) for k in P],float);org=info[:,:3]
 # --- position belongs to the player's last acknowledged command (a repeated ack = repeated
 # position, a +2 ack = double step), so resample it over ack number on a slowly drifting offset ---
 ack=np.array([struct.unpack_from('<i',out[k],85)[0] for k in P],float)
 if (np.diff(ack)<0).any():sys.exit(f'The command count restarts at about tick {old[np.flatnonzero(np.diff(ack)<0)[0]+1]}. Repair the parts before and after it separately.')
 want=np.maximum.accumulate(new-smooth(new-ack))
 g=np.r_[True,np.diff(ack)>0]
 rate=np.linalg.norm(np.diff(org[g],axis=0),axis=1)/np.diff(ack[g])
 cuts=ack[g][1:][rate>100] # teleports/respawns stay hard cuts
 seg,gseg=np.searchsorted(cuts,want,'right'),np.searchsorted(cuts,ack[g],'right')
 org2=org.copy()
 for q in np.unique(seg):
  m,h=seg==q,gseg==q
  if h.any():
   for d in range(3):org2[m,d]=np.interp(want[m],ack[g][h],org[g][h,d])

 # --- aim: every stored input holds the exact aim, numbered without gaps. localViewAngles is the
 # newest input's aim; viewAngles adds view punch and shake, which is carried over separately ---
 wrap=lambda a:(a+180)%360-180
 u=np.r_[True,np.diff(old)>0]
 resample=lambda a:np.stack([np.interp(new,old[u],np.unwrap(a[:,d],period=360)[u]) for d in range(a.shape[1])],1)
 U=[k for k in range(sync+1,len(C)) if C[k][0]==5];cmd=[usercmd(k) for k in U];exact=False;place={}
 if len(U)>30 and all(c[0] is not None for c in cmd):
  num=np.array([c[0] for c in cmd]);aim=np.array([c[1] for c in cmd]);last=np.searchsorted(U,P)-1;ok=last>=0
  exact=(np.diff(num)>0).all() and ok.any() and np.mean(abs(wrap(aim[last[ok]]-info[ok,6:])).max(1)<.01)>.95
 if exact:
  num=num.astype(float);have=num[np.maximum(last,0)]
  turn=np.maximum.accumulate(new-smooth(new-have))
  # a slow game makes several inputs in one frame, all with the same aim. Keep one per frame, so a turn
  # is a slope and not a staircase. Only runs as short as the hitches around them count as one frame
  ut=np.array([C[k][1] for k in U]);n=len(U)
  size=lambda new_run:np.diff(np.r_[np.flatnonzero(np.r_[True,new_run]),n])
  a=size(np.diff(ut)>0);busy=np.maximum(np.repeat(a,a),np.r_[np.maximum(np.diff(ut),0),0])
  hitch=np.lib.stride_tricks.sliding_window_view(np.pad(busy,33,mode='edge'),67).max(1)
  b=size(abs(wrap(np.diff(aim,axis=0))).max(1)>0);last_of=np.r_[np.repeat(b,b)[1:]*0+(np.diff(np.repeat(np.arange(len(b)),b))>0),1]>0
  f=last_of|(np.repeat(b,b)>np.where(hitch>1,hitch+1,1))
  local=np.stack([np.interp(turn,num[f],np.unwrap(aim[:,d],period=360)[f]) for d in range(3)],1)
  ang2=np.hstack([local+resample(wrap(info[:,3:6]-info[:,6:])),local])
  # inputs go one per tick on the same count
  s,f=np.unique(turn,return_index=True)
  for i,k in enumerate(U):
   if k>P[0]:
    n=num[i];place[k]=int(round(float(np.interp(n,s,new[f])+max(0,n-s[-1])-max(0,s[0]-n))))
 else:
  print('note: could not match inputs to aim; using the recorded timing for both');ang2=resample(info[:,3:])
 ang2=wrap(ang2)
 for i,k in enumerate(P):
  struct.pack_into('<i',out[k],1,int(new[i]));struct.pack_into('<9f',out[k],9,*org2[i],*ang2[i])

 # --- write order: packets and console commands keep theirs; each input goes to its own tick, but
 # always before a packet that acknowledges it ---
 order=list(range(P[0]));tick={};now=int(new[0]);wait=[(place[k],num[i],k) for i,k in enumerate(U) if k in place];w=0;pi={k:i for i,k in enumerate(P)};shift=int(new[0]-old[0])
 def emit(k,v):
  global now
  now=min(max(now,v),HI);struct.pack_into('<i',out[k],1,now);order.append(k)
 for k in range(P[0],len(C)):
  if k in place:continue
  if k in pi:i=pi[k];v=int(new[i]);shift=v-int(old[i]);a=ack[i]
  else:v=C[k][1]+shift;a=-1;nxt=np.searchsorted(P,k);v=min(v,int(new[nxt])) if nxt<len(P) else v
  while w<len(wait) and (wait[w][0]<min(v,HI) or wait[w][1]<=a):emit(wait[w][2],min(wait[w][0],v));w+=1
  emit(k,v)
 for v,_,k in wait[w:]:emit(k,v)

 one=lambda x:f'{np.mean(abs(np.diff(x)-np.diff(new).mean())<.9):.0%}'
 it=lambda q:np.array([struct.unpack_from('<i',q[k],1)[0] for k in order if C[k][0]==5 and k>P[0]])
 print(f'packets {len(P)}, evenly spaced: {one(old)} before, {one(new)} after')
 if place:
  a=np.array([C[k][1] for k in U if k in place]);print(f'inputs {len(a)}, one per tick: {np.mean(np.diff(a)==1):.0%} before, {np.mean(np.diff(it(out))==1):.0%} after')
 print('teleports kept',len(cuts))
 gap=[(int(new[i]),int(new[i+1])) for i in np.flatnonzero(np.diff(new)>10)]
 if gap:print('note: nothing was recorded between these ticks, so movement there is estimated:',', '.join(f'{a}-{b}' for a,b in gap[:10]))
with dst.open('wb') as f:
 f.write(data[:1072])
 for k in order:f.write(out[k])
 f.write(struct.pack('<Bi',7,HI+1))
print('wrote',dst.name,dst.stat().st_size)
