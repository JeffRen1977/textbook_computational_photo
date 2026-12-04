"""T13 translation trajectories, causal/noncausal smoothing and common crop."""
import argparse,json
from pathlib import Path
import numpy as np
from ..chapter_08.registration import estimate,remap

def smooth_path(path,k=.25,lookahead=0):
    p=np.asarray(path,float)
    if p.ndim!=2 or p.shape[1]!=2 or not 0<k<=1 or lookahead<0:raise ValueError('trajectory contract')
    if lookahead:return np.array([p[max(0,i-lookahead):min(len(p),i+lookahead+1)].mean(axis=0) for i in range(len(p))])
    out=[p[0]]
    for x in p[1:]:out.append((1-k)*out[-1]+k*x)
    return np.array(out)

def common_crop(masks):
    valid=np.asarray(masks,bool).all(axis=0);h,w=valid.shape;heights=np.zeros(w,int);best=(0,(0,0,0,0))
    for y in range(h):
        heights=np.where(valid[y],heights+1,0);stack=[]
        for x in range(w+1):
            current=heights[x] if x<w else 0;start=x
            while stack and stack[-1][1]>current:
                start,height=stack.pop();area=height*(x-start)
                if area>best[0]:best=(area,(start,y-height+1,x,y+1))
            if current>0 and (not stack or stack[-1][1]<current):stack.append((start,int(current)))
    return best[1]

def stabilize(frames,source_valid=None,lookahead=0):
    a=np.asarray(frames,float);m=np.ones(a.shape[:3],bool) if source_valid is None else np.asarray(source_valid,bool)
    path=[];confidence=[]
    for i,frame in enumerate(a):
        e={'dx':0,'dy':0,'success':True} if i==0 else estimate(a[0],frame,4,source_valid=m[i],reference_valid=m[0])
        if not e['success']:raise ValueError('unreliable trajectory; segment/recover explicitly')
        path.append([e['dx'],e['dy']]);confidence.append(e)
    desired=smooth_path(path,lookahead=lookahead);out=[];masks=[]
    for frame,mask,p,q in zip(a,m,path,desired):
        image,v=remap(frame,p[0]-q[0],p[1]-q[1],mask);out.append(image);masks.append(v)
    return np.array(out),np.array(masks),{'path':path,'desired':desired.tolist(),'crop_xyxy':common_crop(masks),'confidence':confidence,'lookahead_frames':lookahead}

def experiment(output):
    rng=np.random.default_rng(1303);scene=rng.random((24,32,3));frames=[];masks=[];truth=[]
    for i in range(18):
        p=[round(np.sin(i*.15))+(-1)**i,round(np.sin(i*.12))];a,m=remap(scene,-p[0],-p[1]);frames.append(a);masks.append(m);truth.append(p)
    report={}
    for label,lookahead in [('causal',0),('lookahead2',2)]:
        out,v,s=stabilize(frames,masks,lookahead);path=np.array(s['path']);desired=np.array(s['desired']);x0,y0,x1,y1=s['crop_xyxy']
        assert v[:,y0:y1,x0:x1].all()
        report[label]={**s,'raw_acceleration_rms':float(np.sqrt(np.mean(np.diff(path,n=2,axis=0)**2))),'desired_acceleration_rms':float(np.sqrt(np.mean(np.diff(desired,n=2,axis=0)**2))),'crop_fraction':(x1-x0)*(y1-y0)/(24*32),'declared_lookahead_ms':lookahead*1000/30}
    output.mkdir(parents=True,exist_ok=True);np.savez(output/'sequence.npz',frames=frames,valid=masks,truth_path=truth,timestamps_ms=np.arange(18)*1000/30)
    (output/'video.json').write_text(json.dumps(report,indent=2)+'\n');print({k:{n:v[n] for n in ['raw_acceleration_rms','desired_acceleration_rms','crop_fraction','declared_lookahead_ms']} for k,v in report.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
