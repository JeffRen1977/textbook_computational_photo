"""T10 same-exposure reconstruction and correlation-limited noise reduction."""
import argparse,json,time
from pathlib import Path
import numpy as np
from ..chapter_08.registration import estimate,remap

def reconstruct(frames,valid=None,align=True,robust=True,tau=.06):
    a=np.asarray(frames,float)
    if a.ndim!=4 or a.shape[-1]!=3 or len(a)<1:raise ValueError('burst shape')
    masks=np.isfinite(a).all(axis=-1) if valid is None else np.asarray(valid,bool)&np.isfinite(a).all(axis=-1)
    aligned=[a[0]];accepted=[masks[0]];shifts=[]
    for k in range(1,len(a)):
        e=estimate(a[0],a[k],reference_valid=masks[0],source_valid=masks[k]) if align else {'dx':0,'dy':0,'success':True}
        b,m=remap(a[k],e['dx'],e['dy'],masks[k]);m&=e['success']
        if robust:m&=~((abs(b-a[0]).max(axis=-1)>tau)&masks[0])
        aligned.append(b);accepted.append(m);shifts.append(e)
    accepted=np.asarray(accepted);count=accepted.sum(axis=0);out=np.sum(np.where(accepted[...,None],aligned,0),axis=0)/np.maximum(count,1)[...,None]
    out[count==0]=a[0][count==0]
    return out,count>0,{'counts':count,'shifts':shifts}

def noise_trials(n,rho,repeats=4000):
    rng=np.random.default_rng(1005);shared=rng.normal(0,.03,(repeats,1));ind=rng.normal(0,.03,(repeats,n))
    values=(np.sqrt(rho)*shared+np.sqrt(1-rho)*ind).mean(axis=1)
    return {'N':n,'rho':rho,'variance_theory':.03**2*(1+(n-1)*rho)/n,'variance_observed':float(values.var(ddof=1)),'independent_bursts':repeats}

def generate(seed=1005,motion=False,n=9):
    rng=np.random.default_rng(seed);truth=rng.uniform(.05,.7,(24,32,3));frames=[];valid=[]
    for k in range(n):
        scene=truth.copy()
        if motion and k:scene[8:14,12:20]=.2
        a,m=remap(scene,-(k%3),0);frames.append(a+rng.normal(0,.015,a.shape));valid.append(m)
    return np.asarray(frames),np.asarray(valid),truth

def experiment(output):
    output.mkdir(parents=True,exist_ok=True);rows=[]
    for kind,motion in [('static',False),('motion',True)]:
        a,m,t=generate(motion=motion)
        for n in (1,4,9):
            for method,align,robust in [('direct',False,False),('aligned',True,False),('robust',True,True)]:
                before=time.perf_counter_ns();o,v,s=reconstruct(a[:n],m[:n],align,robust);elapsed=(time.perf_counter_ns()-before)/1e6
                region=np.zeros(v.shape,bool);region[8:14,12:20]=True;region&=v
                rows.append({'scene':kind,'N':n,'method':method,'linear_mse':float(np.mean((o[v]-t[v])**2)), 'moving_region_mse':float(np.mean((o[region]-t[region])**2)),'coverage':float(v.mean()),'effective_frames_mean':float(s['counts'].mean()),'input_float64_bytes':int(a[:n].nbytes),'process_ms':elapsed})
    noise=[noise_trials(n,rho) for n in (1,4,9) for rho in (0,.25)]
    assert all(abs(r['variance_observed']/r['variance_theory']-1)<.08 for r in noise)
    (output/'burst.json').write_text(json.dumps({'comparisons':rows,'noise_trials':noise,'input_domain':'linear same exposure; synthetic truth; no capture latency measured'},indent=2)+'\n');print(json.dumps(rows,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
