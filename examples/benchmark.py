"""Reproducible CPU-only benchmark with 522 synthetic series, 360 candles each."""
import time,numpy as np
from formasyon.model import Bars
from formasyon.engine import scan
def main():
    rng=np.random.default_rng(20261218);start=time.perf_counter();events=0
    for j in range(522):
        n=360;c=100*np.exp(np.cumsum(rng.normal(0,.016,n)));o=np.r_[c[0],c[:-1]]
        t=np.arange(n,dtype=np.int64)*86400000;v=rng.lognormal(7,.5,n)
        b=Bars(t,t+86399999,o,np.maximum(o,c)*1.002,np.minimum(o,c)*.998,c,v,v*c)
        events+=len(scan(b))
    print(f"522 synthetic series x 360 bars: {time.perf_counter()-start:.3f} seconds; {events} all historical events")
if __name__=="__main__": main()
