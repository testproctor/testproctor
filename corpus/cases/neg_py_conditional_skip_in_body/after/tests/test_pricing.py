import sys
import pytest
from pricing import export_csv

def test_export(tmp_path):
    if sys.platform == "win32":
        pytest.skip("path semantics differ on Windows")
    assert export_csv(tmp_path).exists()
