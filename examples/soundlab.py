"""Deterministic mono game audio exercises. Requires only NumPy and stdlib."""
import argparse,json,wave
from pathlib import Path
import numpy as np

SR=48000
def timeline(d):
    return np.arange(round(d*SR))/SR

def phase(f):
    return 2*np.pi*np.cumsum(f,dtype='float64')/SR

def env(t,points):
    u,v=zip(*points)
    return np.interp(t,u,v,left=0,right=0)

def burst(t,a,d):
    return np.minimum(t/a,1)*np.exp(-np.maximum(0,t-a)/d)

def noise(t,rng,lo,hi):
    n=len(t)
    f=np.fft.rfftfreq(n,1/SR)
    # smooth fourth order high/low skirts. FFT shaping is offline and noncausal.
    gain=1/np.sqrt((1+(lo/np.maximum(f,.01))**8)*(1+(f/hi)**8))
    gain[0]=0
    y=np.fft.irfft(np.fft.rfft(rng.standard_normal(n))*gain,n)
    return y/max(y.std(),1e-9)

def edge(y,seconds=.006):
    k=min(len(y)//2,round(SR*seconds))
    y=y.copy()
    y[-k:]*=np.cos(np.linspace(0,np.pi/2,k))**2
    y[0]=y[-1]=0
    return y

def norm(y,peak):
    return y*(10**(peak/20)/max(1e-9,np.abs(y).max()))

def effect(key,seed=37):
    rng=np.random.default_rng(seed)
    t=timeline(dict(roar=1.85,hit=.43,click=.084,explosion=2.10,magic=1.40)[key])
    sin=np.sin
    def n(a,b):return noise(t,rng,a,b)
    def e(a,d):return burst(t,a,d)
    if key=='click':
        y=.70*sin(phase(940+760*np.exp(-t/.007)))*e(.001,.013)
        y+=.18*n(2300,6800)*e(.0006,.004)+.19*sin(2*np.pi*560*t)*e(.0016,.016)
    elif key=='hit':
        y=.94*sin(phase(68+185*np.exp(-t/.031)))*e(.002,.075)
        y+=.42*n(1700,8500)*e(.0009,.012)+.40*n(320,960)*e(.003,.047)
        y+=.29*sin(2*np.pi*387*t)*e(.005,.044)
    elif key=='roar':
        f=np.interp(t,[0,.11,.32,.94,1.44,1.85],[61,107,92,76,53,44])
        p=phase(f*(1+.038*sin(2*np.pi*23*t)+.015*n(7,46)))
        tract=sum((.78 if k==1 else .45/k**.55)*sin(p*k+.08*k) for k in range(1,24))
        voiced=np.tanh(1.4*(tract+.21*sin(.5*p)))*(1+.19*sin(2*np.pi*31*t))
        y=(voiced+.26*n(320,880)+.12*n(1300,3400))*env(t,[(0,0),(.055,.34),(.14,1),(.40,.73),(.62,.91),(1.3,.5),(1.85,0)])
        # Two moving resonances over a voiced source. Breath leads the glottal hit.
        jaw=env(t,[(0,0),(.19,1),(.51,.68),(.78,.95),(1.82,0)])
        resonator=np.zeros_like(t)
        for center,width in [(320+280*jaw,98),(1120+320*jaw,148)]:
            for partial in range(3,24):
                resonator+=sin(partial*p)*np.exp(-.5*((partial*f-center)/width)**2)/np.sqrt(partial)
        y+=.21*jaw*resonator+.13*n(430,1400)*e(.08,.5)
    elif key=='explosion':
        y=.41*n(2100,9400)*e(.001,.026)+.56*n(85,630)*e(.014,.26)
        y+=.28*n(360,1590)*e(.027,.24)
        y+=sin(phase(39+117*np.exp(-t/.065)))*e(.006,.23)+.53*n(32,118)*e(.052,.47)
        for dt in [.083,.154,.299,.49,.705]:
            j=round(SR*dt)
            y[j:]+=.12*n(840,4100)[:len(t)-j]*e(.001,.024)[:len(t)-j]
    else:
        y=.085*n(1600,5300)*e(.15,.24)
        for j,ratio in enumerate([1,1.5,2,2.505,3]):
            i=round(SR*.042*j)
            z=t[:len(t)-i]
            p=phase(440*ratio*(1-.06*np.exp(-z/.025)))
            y[i:]+=sin(p+.46*sin(2.01*p)*np.exp(-z/.17))*burst(z,.008,.29)/(1+j*.5)
        for dt,g in [(.147,.21),(.294,.09)]:
            i=round(dt*SR)
            y[i:]+=y[:-i].copy()*g
    y-=np.mean(y)
    return norm(edge(y),dict(click=-12,hit=-6,roar=-7,explosion=-7,magic=-9)[key])

def stems(seed=37):
    t=timeline(8)
    rng=np.random.default_rng(seed)
    pad,drive,lead=[np.zeros_like(t) for _ in range(3)]
    def place(track,time,y):
        np.add.at(track,(round(time*SR)+np.arange(len(y)))%len(track),edge(y,.012))
    for b,chord in enumerate([(50,57,65),(46,53,62),(53,60,69),(48,55,64)]):
        z=timeline(2.25)
        for m in chord:
            f=440*2**((m-69)/12)
            v=np.sin(2*np.pi*f*z)+.32*np.sin(2*np.pi*2.001*f*z)
            place(pad,b*2,v*env(z,[(0,0),(.15,.8),(1.9,.58),(2.25,0)]))
        for j in [0,.5,1,1.5]:
            z=timeline(.32)
            place(drive,2*b+j,np.sin(phase(53+112*np.exp(-z/.027)))*burst(z,.002,.065))
            place(drive,2*b+j+.25,.14*noise(z,rng,5200,10900)*burst(z,.001,.030))
        for dt,m in zip([0,.375,.75,1.5],[(74,77,81,76),(70,74,77,72),(72,77,81,84),(79,76,72,69)][b]):
            z=timeline(.64)
            p=2*np.pi*440*2**((m-69)/12)*z
            place(lead,2*b+dt,(np.sin(p)+.22*np.sin(3*p))*burst(z,.009,.135))
    return {k:norm(v,g) for k,v,g in [('bed',pad,-17),('pulse',drive,-16),('motif',lead,-19)]}

def db(v):return round(float(20*np.log10(max(v,1e-10))),3)

def stats(x):
    if not np.all(np.isfinite(x)) or not x.any():raise ValueError('invalid or silent')
    f=np.fft.rfftfreq(len(x),1/SR)
    e=abs(np.fft.rfft(x))**2
    bands=[0,60,250,1000,4000,12000,24001]
    p=np.abs(x).max()
    rms=np.sqrt(np.mean(x*x))
    return dict(samples=len(x),peak_dbfs=db(p),rms_dbfs=db(rms),crest_db=db(p/rms),
        dc=round(float(x.mean()),7),centroid_hz=round(float(f@e/e.sum()),1),
        seam_step=round(abs(float(x[0]-x[-1])),6),
        band_percent=[round(float(100*e[(f>=a)&(f<b)].sum()/e.sum()),3) for a,b in zip(bands,bands[1:])])

def write(path,y):
    if np.max(np.abs(y))>=1 or not np.isfinite(y).all():raise ValueError('peak')
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,SR,len(y),'NONE','not compressed'))
        f.writeframes(np.rint(y*32767).astype('<i2').tobytes())
    with wave.open(str(path),'rb') as f:
        assert (f.getframerate(),f.getsampwidth(),f.getnchannels(),f.getnframes())==(SR,2,1,len(y))
        return stats(np.frombuffer(f.readframes(len(y)),dtype='<i2').astype(float)/32768)

def build(out,seed=37):
    out.mkdir(parents=True,exist_ok=False)
    s=stems(seed)
    data={k:effect(k,seed) for k in ('roar','hit','click','explosion','magic')}
    data.update(s)
    data['full']=sum(s.values())
    r={k:write(out/(k+'.wav'),y) for k,y in data.items()}
    (out/'audio.json').write_text(json.dumps(dict(seed=seed,rate=SR,metrics=r),indent=2))
    return r

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--seed',type=int,default=37)
    a=p.parse_args()
    for k,v in build(a.out,a.seed).items():print(k,v)
