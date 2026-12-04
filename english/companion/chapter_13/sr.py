"""T14 declared 2x forward model and fitted phase reconstruction."""
import argparse,json
from pathlib import Path
import numpy as np
from ..chapter_07.evaluation import box3

def scene(seed,size=24):
    rng=np.random.default_rng(seed);y,x=np.indices((size,size));a=np.full((size,size),.25)
    for _ in range(4):a+=rng.uniform(.02,.09)*np.sin(x*rng.uniform(.08,.6)+y*rng.uniform(.08,.6)+rng.uniform(0,6))
    left=int(rng.integers(3,12));top=int(rng.integers(3,12));a[top:top+8,left:left+8]+=rng.uniform(.15,.35)
    return np.clip(a,0,1)

def degrade(high,phase=(0,0),blur=True):
    if phase not in ((0,0),(0,1),(1,0),(1,1)):raise ValueError('sampling phase')
    a=box3(high) if blur else np.asarray(high,float)
    return a[phase[0]::2,phase[1]::2]

def patches(low):
    a=np.asarray(low,float);h,w=a.shape;p=np.pad(a,1,mode='edge')
    return np.column_stack([p[r:r+h,c:c+w].ravel() for r in range(3) for c in range(3)]+[np.ones(h*w)])

def targets(high):
    a=np.asarray(high,float)
    if a.ndim!=2 or any(n%2 for n in a.shape):raise ValueError('even scalar target')
    return np.column_stack([a[r::2,c::2].ravel() for r in range(2) for c in range(2)])

def assemble(phases,shape):
    h,w=shape;p=np.asarray(phases,float)
    if p.shape!=(h*w,4):raise ValueError('phase output contract')
    out=np.zeros((h*2,w*2))
    for k in range(4):out[k//2::2,k%2::2]=p[:,k].reshape(h,w)
    return out

def fit_linear(x,y,ridge=.001):
    return np.linalg.solve(x.T@x+ridge*np.eye(x.shape[1]),x.T@y)

def bilinear(low):
    a=np.asarray(low);h,w=a.shape;x=np.arange(w);y=np.arange(h)
    rows=np.array([np.interp(np.arange(w*2)/2,x,row) for row in a])
    return np.array([np.interp(np.arange(h*2)/2,y,rows[:,c]) for c in range(w*2)]).T

def dataset(seeds):
    high=[scene(s) for s in seeds];low=[degrade(a) for a in high]
    return np.concatenate([patches(a) for a in low]),np.concatenate([targets(a) for a in high])

def experiment(output):
    train=list(range(100,120));x,y=dataset(train);weights=fit_linear(x,y);rows=[]
    for seed in range(300,305):
        high=scene(seed)
        for kind,phase,blur in [('matched',(0,0),True),('wrong_phase',(1,1),True),('no_blur',(0,0),False)]:
            low=degrade(high,phase,blur)
            for method,out in [('nearest',np.repeat(np.repeat(low,2,0),2,1)),('bilinear',bilinear(low)),('fitted',assemble(patches(low)@weights,low.shape))]:
                rows.append({'scene':seed,'degradation':kind,'method':method,'linear_mse_interior':float(np.mean((out[2:-2,2:-2]-high[2:-2,2:-2])**2))})
    output.mkdir(parents=True,exist_ok=True);np.save(output/'linear-weights.npy',weights)
    (output/'sr.json').write_text(json.dumps({'train_scene_seeds':train,'test_scene_seeds':list(range(300,305)),'forward_model':'edge-replicated 3x3 uniform blur; downsample at row/col phase(0,0); scale2','phase_head':'00,01,10,11 offsets relative to each lowres cell','rows':rows},indent=2)+'\n');print('SR:',len(rows),'comparisons')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
