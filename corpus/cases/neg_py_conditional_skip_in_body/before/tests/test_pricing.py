from pricing import export_csv

def test_export(tmp_path):
    assert export_csv(tmp_path).exists()
