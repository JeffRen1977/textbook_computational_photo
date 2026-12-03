"""T16 bounded timestamp association and explicit owned-buffer lifetime."""
import argparse,json
from collections import OrderedDict,deque
from pathlib import Path

class Buffer:
 def __init__(self,timestamp,data,width,height,row_stride,pixel_stride=1):
  self.timestamp=timestamp;self.data=data;self.width=width;self.height=height;self.row_stride=row_stride;self.pixel_stride=pixel_stride;self.closed=False;self.close_count=0
 def copy_plane(self):
  if self.closed:raise ValueError('use after release')
  if min(self.width,self.height,self.pixel_stride)<=0 or self.row_stride<(self.width-1)*self.pixel_stride+1 or len(self.data)<(self.height-1)*self.row_stride+(self.width-1)*self.pixel_stride+1:raise ValueError('plane bounds')
  return bytes(self.data[y*self.row_stride+x*self.pixel_stride] for y in range(self.height) for x in range(self.width))
 def close(self):
  if self.closed:raise ValueError('double release')
  self.closed=True;self.close_count+=1

class Ledger:
 def __init__(self,capacity=2,ttl=5,processor=None):
  if capacity<1 or ttl<=0:raise ValueError('capacity/ttl')
  self.capacity=capacity;self.ttl=ttl;self.processor=processor or (lambda frame,payload:len(payload));self.results=OrderedDict();self.images=OrderedDict();self.trace=deque(maxlen=256);self.finished=OrderedDict();self.peak_images=0
 def _remember(self,ts):
  self.finished[ts]=True
  if len(self.finished)>128:self.finished.popitem(last=False)
 def result(self,frame,timestamp,now):
  if timestamp in self.finished:return
  if timestamp in self.results:
   if self.results[timestamp][0]!=frame:raise ValueError('conflicting result timestamp')
   return
  self.results[timestamp]=(frame,now);self._drain(timestamp);self._bound()
 def image(self,buffer,now):
  ts=buffer.timestamp
  if ts in self.images or ts in self.finished:
   buffer.close();self.trace.append({'timestamp':ts,'state':'duplicate-image-released'});return
  self.images[ts]=(buffer,now);self._drain(ts);self._bound();self.peak_images=max(self.peak_images,len(self.images))
 def _drain(self,ts):
  if ts not in self.results or ts not in self.images:return
  frame,_=self.results.pop(ts);buffer,_=self.images.pop(ts)
  try:
   value=self.processor(frame,buffer.copy_plane());self.trace.append({'frame':frame,'timestamp':ts,'state':'processed','value':value})
  except Exception as exc:self.trace.append({'frame':frame,'timestamp':ts,'state':'processing-error','error':type(exc).__name__})
  finally:buffer.close();self._remember(ts)
 def _bound(self):
  for store in (self.images,self.results):
   while len(store)>self.capacity:
    ts,item=store.popitem(last=False)
    if store is self.images:item[0].close()
    if ts in self.images:self.images.pop(ts)[0].close()
    self.results.pop(ts,None);self._remember(ts);self.trace.append({'timestamp':ts,'state':'overflow-drop'})
 def expire(self,now):
  timestamps={ts for store in (self.images,self.results) for ts,item in store.items() if now-item[1]>=self.ttl}
  for ts in sorted(timestamps):
   if ts in self.images:self.images.pop(ts)[0].close()
   self.results.pop(ts,None);self._remember(ts);self.trace.append({'timestamp':ts,'state':'timeout'})
 def reset(self):
  for buffer,_ in self.images.values():buffer.close()
  self.images.clear();self.results.clear();self.finished.clear();self.trace.append({'state':'lifecycle-reset'})

def experiment(output):
 buffers=[Buffer(i,bytes(range(16)),3,2,8,2) for i in range(8)];ledger=Ledger(processor=lambda frame,payload: (_ for _ in ()).throw(RuntimeError()) if frame==2 else len(payload))
 ledger.image(buffers[0],0);ledger.result(0,0,1);ledger.result(2,2,1);ledger.image(buffers[2],1)
 for i in [1,3,4,5]:ledger.image(buffers[i],2)
 ledger.expire(8);ledger.result(7,7,9);ledger.image(buffers[7],9);ledger.image(buffers[6],10);ledger.reset()
 assert all(b.close_count==1 for b in buffers) and not ledger.images and not ledger.results
 output.mkdir(parents=True,exist_ok=True);report={'trace':list(ledger.trace),'close_counts':[b.close_count for b in buffers],'peak_pending_images':ledger.peak_images,'mode':'offline owned-byte replay; TTL/arrival clock simulated, no device measurements'}
 (output/'replay.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);experiment(p.parse_args().output)
