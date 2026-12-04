"""T12 linear layer rendering and static-mask temporal flicker experiment."""
import argparse,json
from pathlib import Path
import numpy as np
from ..chapter_03.isp import encode_srgb

def masked_blur(image,weight,radius=3):
    a=np.asarray(image,float);m=np.asarray(weight,float)
    if a.ndim!=3 or a.shape[-1]!=3 or m.shape!=a.shape[:2] or np.any((m<0)|(m>1)) or radius<0:raise ValueError('layer contract')
    h,w=m.shape;p=np.pad(a*m[...,None],((radius,radius),(radius,radius),(0,0)));q=np.pad(m,radius);num=np.zeros_like(a);den=np.zeros_like(m)
    for y in range(2*radius+1):
        for x in range(2*radius+1):num+=p[y:y+h,x:x+w];den+=q[y:y+h,x:x+w]
    out=num/np.maximum(den,1e-12)[...,None];out[den==0]=a[den==0]
    return out,den>0

def render(image,alpha,radius=3):
    a=np.asarray(image,float);alpha=np.asarray(alpha,float);background,v=masked_blur(a,1-alpha,radius)
    return alpha[...,None]*a+(1-alpha[...,None])*background,v|(alpha==1)

def smooth_alpha(previous,current,k=.25):
    if not 0<k<=1:raise ValueError('temporal gain')
    return (1-k)*np.asarray(previous)+k*np.asarray(current)

def radius_from_depth(depth,valid,focus_m=1.,scale_px_m=8.,maximum_px=6.):
    """Declared inverse-depth radius, not an optically calibrated lens model."""
    z=np.asarray(depth,float);m=np.asarray(valid,bool)&np.isfinite(z)&(z>0)
    if not np.isfinite([focus_m,scale_px_m,maximum_px]).all() or focus_m<=0 or scale_px_m<0 or maximum_px<0 or z.shape!=m.shape:raise ValueError('depth/blur contract')
    radius=np.full(z.shape,np.nan);radius[m]=np.minimum(maximum_px,scale_px_m*abs(1/z[m]-1/focus_m))
    return radius,m

def render_depth(image,alpha,depth,depth_valid,focus_m=1.):
    radius,valid=radius_from_depth(depth,depth_valid,focus_m);buckets=np.rint(np.nan_to_num(radius)).astype(int)
    out=np.asarray(image,float).copy();support=valid.copy()
    for r in np.unique(buckets[valid]):
        candidate,available=render(image,alpha,int(r));selected=valid&(buckets==r);out[selected]=candidate[selected];support[selected]&=available[selected]
    return out,support,radius

def experiment(output):
    from PIL import Image
    h,w=24,32;alpha=np.zeros((h,w));alpha[:,12:20]=1;image=np.zeros((h,w,3))+[.1,.2,.8];image[alpha==1]=[.8,.1,.1]
    naive,_=masked_blur(image,np.ones_like(alpha));naive=alpha[...,None]*image+(1-alpha[...,None])*naive
    layered,v=render(image,alpha);boundary=np.zeros_like(alpha,dtype=bool);boundary[:,9:12]=True;boundary[:,20:23]=True
    seq=[np.roll(alpha,(-1)**i,axis=1) for i in range(12)];filtered=[seq[0]]
    for a in seq[1:]:filtered.append(smooth_alpha(filtered[-1],a))
    raw_flicker=float(np.mean(abs(np.diff(seq,axis=0))));smooth_flicker=float(np.mean(abs(np.diff(filtered,axis=0))))
    depth=np.where(alpha==1,1.,3.);depth[0,0]=0;depth_image,depth_valid,radius=render_depth(image,alpha,depth,np.ones((h,w),bool))
    assert not depth_valid[0,0] and abs(radius[0,1]-16/3)<1e-12
    report={'naive_background_boundary_rmse':float(np.sqrt(np.mean((naive[boundary]-image[boundary])**2))), 'layered_background_boundary_rmse':float(np.sqrt(np.mean((layered[boundary]-image[boundary])**2))), 'static_mask_flicker_raw':raw_flicker,'static_mask_flicker_smoothed':smooth_flicker,'depth_mapping':{'focus_m':1.,'scale_px_m':8.,'background_depth_m':3.,'background_radius_px':float(radius[0,1]),'valid_fraction':float(depth_valid.mean()),'implementation':'nearest integer radius buckets; invalid depth remains invalid with sharp fallback'},'limits':'oracle synthetic alpha; real depth uncertainty/matting and moving-mask warping are not solved'}
    assert report['layered_background_boundary_rmse']<1e-12 and smooth_flicker<raw_flicker
    output.mkdir(parents=True,exist_ok=True)
    for name,a in [('naive',naive),('layered',layered)]:Image.fromarray(np.uint8(encode_srgb(a)*255)).save(output/f'{name}.png')
    (output/'portrait.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
