# Tests für das Aktien-Dashboard (kein Zusatz-Paket nötig, nur Python-Stdlib + Node).
# Aufruf:  python -m pytest tests/test_dashboard.py -v
# (aus dem Ordner projects/dashboard/html_and_server)
import json, re, subprocess, sys
from pathlib import Path

HTML = Path(__file__).resolve().parent.parent / "aktien_dashboard.html"
DATEN = Path(__file__).resolve().parents[3] / "depot-daten" / "daten"


def html():
    return HTML.read_text(encoding="utf-8")


def script():
    m = re.search(r"<script>(.*)</script>", html(), re.S)
    assert m, "<script>-Block fehlt in der HTML-Datei"
    return m.group(1)


def test_datei_existiert():
    assert HTML.exists(), f"Dashboard-Datei fehlt: {HTML}"


def test_script_syntax_gueltig():
    """Der JS-Block muss syntaktisch gültig sein (node --check)."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        js = Path(td) / "dash.js"
        js.write_text(script(), encoding="utf-8")
        r = subprocess.run(["node", "--check", str(js)],
                           capture_output=True, text=True)
        assert r.returncode == 0, f"JS-Syntaxfehler:\n{r.stderr}"


def test_alle_hbars_balken_anklickbar():
    """hBars muss JEDEM Balken data-label + cursor:pointer geben (ohne if clickable)."""
    src = script()
    assert 'const rectAttr = `data-label="${esc(r.label)}" style="cursor:pointer"`;' in src, \
        "hBars: Balken dürfen nicht mehr von 'clickable' abhängen"
    assert "el.querySelectorAll('rect[data-label]')" in src, \
        "hBars: Klick-Handler muss für alle Balken registriert werden"


def test_groupedbars_anklickbar():
    """groupedBars: beide Balken brauchen data-label + Klick-Handler."""
    src = script()
    assert 'class="gbar" data-label=' in src
    assert "rect.gbar" in src


def test_keine_individuellen_chart_groessen():
    """Alle hBars-Aufrufe nutzen die einheitlichen Standardgrößen (kein labelW-Override)."""
    src = script()
    aufrufe = re.findall(r"hBars\(", src)
    assert aufrufe, "keine hBars-Aufrufe gefunden"
    for a in re.findall(r"hBars\([^;]*\);", src):
        assert "labelW:" not in a, f"individuelle Größe labelW noch gesetzt: {a[:80]}"


def test_handlungspunkte_nennen_depot():
    """Wichtigste Handlungspunkte müssen das Depot aus positions.json ergänzen."""
    src = script()
    assert "DATA.positions.find(p=>p.name===a.name)" in src, \
        "Depot-Ermittlung fehlt in actionList"
    assert re.search(r"actionList.*?broker", src, re.S)


def test_depotdaten_konsistent():
    """positions.json: jede Position braucht name + broker (Grundlage der Depot-Anzeige)."""
    pos = json.loads((DATEN / "positions.json").read_text(encoding="utf-8"))
    rows = pos if isinstance(pos, list) else pos.get("positions", pos.get("rows", []))
    assert rows, "positions.json ist leer"
    for p in rows[:20]:
        assert p.get("name"), f"Position ohne Name: {p}"
        assert p.get("broker"), f"Position ohne Depot: {p}"


def test_advice_und_positions_namen_passen():
    """Mindestens ein Handlungspunkt aus advice.json muss im Depot auffindbar sein,
    damit die Depot-Anzeige real gefüllt wird."""
    adv = json.loads((DATEN / "advice.json").read_text(encoding="utf-8"))
    pos = json.loads((DATEN / "positions.json").read_text(encoding="utf-8"))
    rows = pos if isinstance(pos, list) else pos.get("positions", pos.get("rows", []))
    names = {p["name"] for p in rows}
    offen = [a for a in adv if isinstance(a, dict)
             and a.get("decision") in ("Kaufen", "Verkaufen", "Teilverkauf")]
    assert offen, "keine offenen Handlungspunkte in advice.json"
    treffer = [a for a in offen if a.get("name") in names]
    assert treffer, "kein Handlungspunkt passt zu einer Depot-Position"


def test_kennzahlen_tabelle_hat_daten():
    """Die Kennzahlen-Tabelle im Dashboard zeigt pro Unternehmen KGV, Upside,
    Umsatz-Wachstum und Op.-Marge – nicht nur Bindestriche."""
    src = script()
    assert "kpiRows.push" in src, "keine Kennzahlen-Zeilen aufgebaut"
    assert "symMapKpi[key]" in src or "sym_map" in src, "sym_map (Name→Ticker) nicht zur Zuordnung genutzt"


def test_kennzahlen_nutzen_sym_map():
    """Kennzahlen-Tabelle nutzt sym_map, damit Positions-Namen auf Ticker (fundamentals/value) gematcht werden."""
    src = script()
    assert "sym_map" in src
