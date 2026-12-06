import json

from stockeval import export
from stockeval.data.demo import DemoProvider


def test_export_payload_shape():
    payload = export.build(["KO", "PETR4.SA"], DemoProvider())
    assert payload["stockeval"] == export.FORMAT_VERSION
    assert {s["ticker"] for s in payload["stocks"]} == {"KO", "PETR4.SA"}
    assert set(payload["macro"]) == {"United States", "Brazil"}
    stock = payload["stocks"][0]
    assert len(stock["prices"]) == 3 * 252
    assert stock["m"]["price"] > 0
    json.dumps(payload)  # serializable


def test_export_cli_writes_file(tmp_path):
    out = tmp_path / "data.json"
    assert export.main(["--demo", "AAPL", "-o", str(out)]) == 0
    assert json.loads(out.read_text())["stocks"][0]["ticker"] == "AAPL"
