from decimal import Decimal
from streamlit.testing.v1 import AppTest
import orders


def test_dashboard(monkeypatch):
    monkeypatch.delenv("SETTLEMENT_ACCOUNT", raising=False)
    app = AppTest.from_file("streamlit_app.py").run()
    assert not app.exception
    assert len(app.selectbox[-1].options) == 10
    app.selectbox[1].select("Failed").run()
    assert len(app.selectbox[-1].options) == 1
    assert app.text[0].value == "Simulated delivery failed"
    app.text_input[0].input("no matches").run()
    assert app.info
    app.button[-1].click().run()
    assert len(app.selectbox[-1].options) == 10


def test_account(monkeypatch):
    a, b = orders.samples()[:2]
    b["execution"]["account"] = "SIM-A2"
    pages = iter(
        [{"items": [b], "next_cursor": "more"}, {"items": [a], "next_cursor": None}]
    )
    monkeypatch.setattr(orders, "fetch", lambda **kwargs: next(pages))
    assert orders.load("SIM-A1") == [a]
    a["execution"].update(price="0.3350", quantity=3)
    assert orders.gross(a) == Decimal("1.01")
