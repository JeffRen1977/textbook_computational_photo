"""T05 interpretable mosaic to display stages, with inspectable arrays."""
import argparse,json
from pathlib import Path
import numpy as np
from ..chapter_02.sensor import normalize

def demosaic(mosaic,pattern):
    x=np.asarray(mosaic,float)
    if x.ndim!=2 or pattern not in ('RGGB','BGGR','GRBG','GBRG'):raise ValueError('mosaic/CFA contract')
    h,w=x.shape;out=np.zeros((h,w,3));kernel=np.array([[1,2,1],[2,4,2],[1,2,1]])
    for k,color in enumerate('RGB'):
        mask=np.array([pattern[(r%2)*2+c%2]==color for r in range(h) for c in range(w)]).reshape(h,w)
        values=np.pad(np.where(mask,x,0),1,mode='constant');weights=np.pad(mask.astype(float),1,mode='constant');num=np.zeros_like(x);den=np.zeros_like(x)
        for r in range(3):
            for c in range(3):num+=kernel[r,c]*values[r:r+h,c:c+w];den+=kernel[r,c]*weights[r:r+h,c:c+w]
        if np.any(den==0):raise ValueError('image too small for color support')
        out[:,:,k]=np.where(mask,x,num/den)
    return out

def encode_srgb(linear):
    z=np.clip(np.asarray(linear,float),0,1)
    return np.where(z<=.0031308,12.92*z,1.055*np.power(z,1/2.4)-.055)

def process(codes,black,white,cfa,gains=(1,1,1),matrix=None):
    raw,valid=normalize(codes,black,white);rgb=demosaic(raw,cfa);balanced=rgb*np.asarray(gains)
    matrix=np.eye(3) if matrix is None else np.asarray(matrix,float)
    if matrix.shape!=(3,3):raise ValueError('CCM shape')
    linear=balanced@matrix.T
    return {'normalized_mosaic':raw,'raw_valid':valid,'camera_rgb':rgb,'balanced_rgb':balanced,'linear_output_rgb':linear,'display_rgb':encode_srgb(linear)}

def experiment(output):
    from PIL import Image
    h,w=24,32;rgb=np.zeros((h,w,3))+[.8,.4,.1];pattern='BGGR'
    mosaic=np.array([rgb[r,c,'RGB'.index(pattern[(r%2)*2+c%2])] for r in range(h) for c in range(w)]).reshape(h,w)
    codes=mosaic*959+64;good=process(codes,[64]*4,1023,pattern);fault=process(codes,[64]*4,1023,'RGGB')
    assert np.max(abs(good['camera_rgb']-rgb))<1e-12
    eng_dir=Path(__file__).resolve().parents[2]
    crop_npz=eng_dir/'data/captures/ch03_p26/ch03_raw_crop_256.npz'
    pack=np.load(crop_npz)
    gains=tuple(float(x) for x in pack['wb_gains']);ccm=pack['ccm']
    transfer=process(pack['codes'],pack['black'].tolist(),float(pack['white']),str(pack['cfa']),gains=gains,matrix=ccm)
    output.mkdir(parents=True,exist_ok=True);np.savez(output/'stages.npz',**good)
    for name,result in [('correct',good),('wrong-phase',fault),('observed-p26-isp',transfer)]:Image.fromarray(np.uint8(np.clip(result['display_rgb'],0,1)*255)).save(output/f'{name}.png')
    report={'correct_camera_rgb_rmse':float(np.sqrt(np.mean((good['camera_rgb']-rgb)**2))),'wrong_phase_rmse':float(np.sqrt(np.mean((fault['camera_rgb']-rgb)**2))),'transfer_source':str(pack['source_frame']),'transfer_valid_fraction':float(transfer['raw_valid'].mean()),'transfer_wb_gains':[round(g,4) for g in gains]}
    (output/'isp.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
