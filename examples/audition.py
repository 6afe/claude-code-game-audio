"""Render the actual stems through quantized intensity changes, then inspect PCM."""
import sys,wave,json
from pathlib import Path
import numpy as np
from soundlab import SR,stats,write,build

def load(path):
    with wave.open(str(path),'rb') as f:
        if (f.getframerate(),f.getnchannels(),f.getsampwidth())!=(SR,1,2):raise ValueError('format')
        x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)/32768
        if len(x)!=f.getnframes():raise ValueError('truncated')
    return x

def check(key,x):
    r=stats(x)
    if r['peak_dbfs']> -1 or r['rms_dbfs']< -45 or abs(r['dc'])>=.001 or r['crest_db']<3:
        raise ValueError('level '+key)
    b=r['band_percent']
    peak_ms=np.argmax(np.abs(x))*1000/SR
    if key=='click' and (b[3]<50 or peak_ms>20 or len(x)>.16*SR):raise ValueError('UI transient')
    if key=='hit' and (b[1]<35 or sum(b[3:])<1 or peak_ms>50):raise ValueError('combat transient')
    if key=='roar' and (len(x)<SR or b[1]<30 or sum(b[2:])<8 or r['centroid_hz']>1200):raise ValueError('vocal body')
    if key=='explosion' and (b[0]<8 or len(x)<SR):raise ValueError('impact tail')
    if key=='magic' and b[2]+b[3]<60:raise ValueError('resonance')
    if key in ('bed','pulse','motif','full') and (len(x)!=8*SR or r['seam_step']>.005):
        raise ValueError('stem timing')
    return r

def transition(stems,cues):
    # Keep all voices phase locked, crossfade gains at the next two-second bar.
    t=np.arange(24*SR)/SR
    mix=np.zeros_like(t)
    for i,k in enumerate(('bed','pulse','motif')):
        g=np.zeros_like(t)+float(i==0)
        for when,level in cues:
            start=np.ceil(when/2)*2
            f=.5-.5*np.cos(np.clip((t-start)/.125,0,1)*np.pi)
            g=g*(1-f)+float(i<=level)*f
        mix+=g*np.tile(stems[k],3)
    return mix

def inspect(root):
    data={n:load(root/(n+'.wav')) for n in ('bed','pulse','motif','full','click','roar','hit','magic','explosion')}
    scores={k:check(k,x) for k,x in data.items()}
    if np.max(np.abs(data['full']-sum(data[k] for k in ('bed','pulse','motif'))))>2.1/32768:raise ValueError('stem mismatch')
    for key,x in [('hit',np.zeros(SR)),('hit',data['hit']*10),('click',data['roar']),('bed',data['bed'][:-1]),('roar',data['roar']+.04)]:
        try:check(key,x)
        except ValueError:continue
        raise RuntimeError('bad file accepted '+key)
    return data,scores

if __name__=='__main__':
    root=Path(sys.argv[1])
    if not root.exists():build(root)
    data,scores=inspect(root)
    cues=[(3.3,1),(7.6,2),(15.4,1),(19.8,0)]
    out=transition(data,cues)
    write(root/'adaptive.wav',out)
    reloaded=load(root/'adaptive.wav')
    scores['adaptive']=check('adaptive',reloaded)
    for i,keys in [(1,['bed']),(5,['bed','pulse']),(9,['full']),(21,['bed'])]:
        wanted=sum(data[k][i%8*SR:i%8*SR+SR] for k in keys)
        if np.max(abs(reloaded[i*SR:(i+1)*SR]-wanted))>3/32768:raise ValueError('state mismatch')
    (root/'decoded.json').write_text(json.dumps(dict(cues=cues,metrics=scores),indent=2))
    print('PASS',len(scores),'decoded signals, 4 states + 5 rejected controls')
