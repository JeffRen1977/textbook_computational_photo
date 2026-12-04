"""T11 rectified integer disparity, consistency and depth uncertainty."""
import argparse,json
from pathlib import Path
import numpy as np
from ..chapter_08.registration import remap

def match(reference,source,max_disparity=6,direction=-1):
    a=np.asarray(reference,float);b=np.asarray(source,float)
    if a.shape!=b.shape or a.ndim!=2 or direction not in (-1,1):raise ValueError('rectified matching contract')
    h,w=a.shape;disp=np.zeros((h,w));valid=np.zeros((h,w),bool);margin=np.zeros((h,w))
    for y in range(1,h-1):
        for x in range(1,w-1):
            scores=[]
            for d in range(max_disparity+1):
                sx=x+direction*d
                if 1<=sx<w-1:scores.append((float(np.mean(abs(a[y-1:y+2,x-1:x+2]-b[y-1:y+2,sx-1:sx+2]))),d))
            scores.sort()
            if len(scores)>1:
                disp[y,x]=scores[0][1];margin[y,x]=scores[1][0]-scores[0][0];valid[y,x]=scores[0][0]<.04 and margin[y,x]>.01
    return disp,valid,margin

def stereo(left,right,max_disparity=6):
    d,v,margin=match(left,right,max_disparity,-1);back,bv,_=match(right,left,max_disparity,1);h,w=d.shape
    yy,xx=np.indices((h,w));sx=np.clip((xx-d).astype(int),0,w-1);consistent=bv[yy,sx]&(abs(d-back[yy,sx])<=.5)
    return d,v&consistent,margin

def depth_from_disparity(disparity,valid,focal_px,baseline_m,sigma_d=.25):
    if focal_px<=0 or baseline_m<=0 or sigma_d<0:raise ValueError('calibration units')
    d=np.asarray(disparity,float);v=np.asarray(valid,bool)&np.isfinite(d)&(d>0)
    z=np.full(d.shape,np.nan);sigma=z.copy();z[v]=focal_px*baseline_m/d[v];sigma[v]=focal_px*baseline_m*sigma_d/d[v]**2
    return z,v,sigma

def experiment(output):
    left=np.random.default_rng(1101).random((24,32));right,m=remap(left,4,0);right[8:14,10:14]=.5
    d,v,margin=stereo(left,right);z,v,sigma=depth_from_disparity(d,v,120,.06)
    assert v.any() and np.median(d[v])==4 and abs(np.median(z[v])-1.8)<1e-12
    bad,_,_=depth_from_disparity(d,v,132,.06)
    output.mkdir(parents=True,exist_ok=True);np.savez(output/'stereo.npz',left=left,right=right,disparity=d,valid=v,depth_m=z,sigma_depth_m=sigma)
    report={'valid_fraction':float(v.mean()),'median_disparity_px':float(np.median(d[v])),'median_depth_m':float(np.median(z[v])),'sigma_depth_m':float(np.median(sigma[v])),'wrong_focal_depth_m':float(np.median(bad[v])),'contract':'synthetic rectified pair, horizontal disparity, f120px B.06m; no real camera calibration'}
    (output/'depth.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
