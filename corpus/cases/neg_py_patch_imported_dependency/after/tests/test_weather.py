from unittest.mock import patch
import requests
from weather import forecast

def test_forecast_parses_payload():
    with patch("requests.get") as get:
        get.return_value.json.return_value = {"t": 21}
        assert forecast("BCN") == 21
