"""Optional. Run inside v1/ after fetch.py and extract.py in a copy of the repository."""
from pathlib import Path
import stream,numpy as np
if __name__=='__main__':
    m=stream.models(stream.load())
    np.savez(Path('rebuilt.npz'),**{k:v[2] for k,v in m.items()})
    with np.load('weights.npz') as a:
        for k,v in m.items():np.testing.assert_allclose(a[k],v[2],atol=1e-7,rtol=1e-6)
    print('Matched reference coefficients.')
