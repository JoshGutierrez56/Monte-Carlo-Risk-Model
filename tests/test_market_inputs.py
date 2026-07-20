import pytest

from market_inputs import fetch_orats_reit_proxy


def test_orats_proxy_rejects_untrusted_ticker():
    with pytest.raises(ValueError):
        fetch_orats_reit_proxy(["VNQ&token=x"], "2024-01-31", token="fake")


def test_http_errors_do_not_expose_token(monkeypatch):
    class Response:
        status_code = 500
        ok = False

    monkeypatch.setattr("market_inputs.requests.get", lambda *args, **kwargs: Response())
    with pytest.raises(RuntimeError) as error:
        fetch_orats_reit_proxy(
            ["VNQ"], "2024-01-31", token="do-not-log-this-token"
        )
    assert "do-not-log-this-token" not in str(error.value)
