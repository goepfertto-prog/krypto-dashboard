from paper_auswertung import decide, yf_ticker


def test_decide():
    assert decide("LONG", 90, 120, [(110, 95, 100), (121, 100, 120)]) == ("win", 120)
    assert decide("LONG", 90, 120, [(125, 85, 100)]) == ("loss", 90)  # beides am Tag -> Stop zuerst
    assert decide("SHORT", 110, 80, [(105, 79, 85)]) == ("win", 80)
    assert decide("LONG", 90, 120, [(110, 95, 100)]) is None  # noch offen
    assert decide("LONG", 50, 500, [(110, 95, 101)] * 60)[0] == "timeout"


def test_yf_ticker():
    assert yf_ticker("BTC/USDT") == "BTC-USD"
    assert yf_ticker("XAUUSD") == "GC=F"
    assert yf_ticker("Gold/Silber") == "GC=F"
    assert yf_ticker("EUR/USD") == "EURUSD=X"
    assert yf_ticker("AAPL") == "AAPL"
    assert yf_ticker("0  PEPE\nName: x") is None
