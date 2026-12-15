import pytest

def test_parquet():
    try:
        import pyarrow
    except ImportError:
        pytest.skip("pyarrow not installed")
    assert pyarrow.__version__
