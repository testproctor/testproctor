import numpy as np
from stats import normalize

def test_normalize():
    np.testing.assert_allclose(normalize(np.array([2.0, 2.0])), [0.5, 0.5])
