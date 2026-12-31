from datetime import date

from paper_auswertung import decide, erster_pruef_tag, yf_ticker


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


def test_erster_pruef_tag():
    # GOOGL und INTC vom 18.12.2026, 00:57 Uhr: Stop fiel noch am selben Handelstag, der Tag muss zählen
    assert erster_pruef_tag("2026-12-18 00:57:04", "GOOGL") == date(2026, 12, 18)
    # Signal am Nachmittag: Die Tageskerze enthält Kurse von vor dem Signal, also erst ab dem Folgetag
    assert erster_pruef_tag("2026-12-24 14:46:29", "NVDA") == date(2026, 12, 25)
    assert erster_pruef_tag("2026-12-10T13:49:51.975524", "INTC") == date(2026, 12, 11)
    # Krypto, Währungen und Rohstoffe handeln auch nachts: immer ab dem Folgetag
    for t in ("BTC-USD", "EURUSD=X", "GC=F"):
        assert erster_pruef_tag("2026-12-18 00:57:04", t) == date(2026, 12, 19)
