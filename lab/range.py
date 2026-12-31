"""Bridge to the original RangeLab 1.0 motion detector and bipartite matcher."""
from pathlib import Path
import sys
import numpy as np
here=Path(__file__).resolve().parents[1]/'v1'
sys.path.insert(0,str(here))
import stream
with np.load(here/'weights.npz') as w:
    ridge=('ridge',0,w['ridge'])
def baseline(grid):return stream.detect(grid,ridge,.18,63,48)
def match(peaks,truth):return stream.match(peaks,truth,15)
