"""T09 linear radiance fusion with explicit invalid output and reference fallback."""
import argparse,json,time
from pathlib import Path
import numpy as np
from .registration import estimate,remap
from ..chapter_03.isp import encode_srgb

def display(radiance):
    z=np.maximum(np.asarray(radiance,float),0)
    return encode_srgb(z/(z+.05))

def fuse(frames,times,valid=None,align=True,reject=True,tau=.02):
    a=np.asarray(frames,float);t=np.asarray(times,float)
    if a.ndim!=4 or a.shape[-1]!=3 or len(t)!=len(a) or np.any(t<=0) or not np.isfinite(t).all():raise ValueError('HDR input/exposure')
    mask=np.isfinite(a).all(axis=-1)&(a>.005).all(axis=-1)&(a<.99).all(axis=-1)
    if valid is not None:mask&=np.asarray(valid,bool)
    norm=a/t[:,None,None,None];aligned=[norm[0]];masks=[mask[0]];shifts=[{'dx':0,'dy':0,'success':True}]
    for k in range(1,len(a)):
        e=estimate(norm[0],norm[k],reference_valid=mask[0],source_valid=mask[k]) if align else {'dx':0,'dy':0,'success':True}
        b,m=remap(norm[k],e['dx'],e['dy'],mask[k]);m&=e['success'];aligned.append(b);masks.append(m);shifts.append(e)
    aligned=np.asarray(aligned);masks=np.asarray(masks);inconsistent=np.zeros_like(masks)
    if reject:
        inconsistent[1:]=(abs(aligned[1:]-aligned[0]).max(axis=-1)>tau)&masks[0]&masks[1:]
        masks[1:]&=~inconsistent[1:]
    count=masks.sum(axis=0);out=np.sum(np.where(masks[...,None],aligned,0),axis=0)/np.maximum(count,1)[...,None]
    out[count==0]=norm[0][count==0]
    return out,count>0,{'counts':count,'inconsistent':inconsistent,'shifts':shifts}

def generate(seed=609,motion=False):
    rng=np.random.default_rng(seed);truth=rng.uniform(.01,.28,size=(24,32,3));frames=[];masks=[]
    for k,t in enumerate([2.,8.]):
        s=truth.copy()
        if motion and k:s[8:14,12:20]=.07
        image,m=remap(s,-2*k,0);frames.append(np.clip(image*t+rng.normal(0,.002,image.shape),0,1));masks.append(m)
    return np.array(frames),np.array(masks),truth

def experiment(output):
    output.mkdir(parents=True,exist_ok=True);report={}
    for name,motion in [('static',False),('motion',True)]:
        frames,m,truth=generate(motion=motion);report[name]={}
        for label,align,reject in [('direct',False,False),('aligned',True,False),('fallback',True,True)]:
            start=time.perf_counter();out,v,s=fuse(frames,[2,8],m,align,reject);elapsed=time.perf_counter()-start
            report[name][label]={'linear_radiance_rmse':float(np.sqrt(np.mean((out[v]-truth[v])**2))),
              'encoded_display_rmse':float(np.sqrt(np.mean((display(out[v])-display(truth[v]))**2))),
              'valid_fraction':float(v.mean()),'rejected_samples':int(s['inconsistent'].sum()),'shifts':s['shifts'],'process_ms':elapsed*1000}
        np.savez(output/f'{name}-inputs.npz',frames=frames,times=[2,8],valid=m,truth=truth)
    out,v,s=fuse(np.ones((2,24,32,3)),[2,8]);assert not v.any()
    report['all_clipped']={'valid_pixels':int(v.sum()),'display_fallback_only':True}
    report['display_contract']='fixed tone z/(z+.05) then sRGB; encoded targets/outputs compared separately from radiance on same validity'
    (output/'hdr.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
