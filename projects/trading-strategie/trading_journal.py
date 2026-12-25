"""Schreibt die Datei trading-journal.xlsx (Hauptordner des Repos) aus signal_log.jsonl und prüft fertige Trades nach.

Jedes Signal steht in genau einer Zeile. Nach dem Ende eines Trades holt pruefe_nach() die Kurse noch einmal aus einer ZWEITEN Quelle
und rechnet das Ergebnis neu. Weicht es ab, steht das in der Spalte "Nachprüfung".
Läuft in der Cloud nach signal_zentrale.py. Aufruf: python trading_journal.py [--ohne-pruefung]
"""
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import kurse as k
import signal_zentrale as s
from kurse import BERLIN, UTC

DATEI = Path(__file__).resolve().parents[2] / "trading-journal.xlsx"
KONTO = 500                 # Beispielkonto in $, in der Datei änderbar
TOLERANZ = {"nq": .12, "us100": .3, "us500": .3, "gold": .4, "btc": .5, "eth": .5}   # erlaubte Abweichung in Prozentpunkten


# ---------- Nachprüfung mit zweiter Quelle ----------

def zweiter_nasdaq(r, minuten, fuenf):
    """Ergebnis eines Nasdaq-Tagestrades aus dem Nasdaq-Future statt aus dem QQQ (1 Minute, nach 7 Tagen 5 Minuten)."""
    def kurs(d, t):
        i = d.index.searchsorted(pd.Timestamp(t))
        return float(d.o.iloc[i]) if i < len(d) and d.index[i] - pd.Timestamp(t) <= pd.Timedelta(minutes=5) else None
    for d in (minuten, fuenf):
        a, b = kurs(d, r["entry_zeit"]), kurs(d, r["exit_zeit"])
        if a and b:
            return (1 if r["direction"] == "LONG" else -1) * (b / a - 1) * 100 - r["abzug_pct"]
    return None


def pruefe_nach(rows, jetzt):
    """Ergänzt r['pruefung'] = {am, text, abweichung, fertig}. Findet sich 10 Tage lang keine zweite Quelle, steht das offen da."""
    neu, future = 0, None
    for r in rows:
        key, p = r.get("zentrale"), r.get("pruefung") or {}
        if not key or r.get("entry") is None or p.get("fertig"):
            continue
        fertig = r.get("ret_pct") is not None
        if not fertig and p.get("ein2"):
            continue
        am, tol = jetzt.astimezone(BERLIN).strftime("%Y-%m-%d"), TOLERANZ[key]
        try:
            if key == "nq":
                if future is None:
                    future = k.lade_intraday("7d", "1m", "NQ=F"), k.lade_intraday("60d", "5m", "NQ=F")
                netto = zweiter_nasdaq(r, *future)
            else:
                if not p.get("ein2"):
                    x = k.kurs_um(key, s.zeit(r["entry_zeit"]), quelle=k.zweite_quelle(r["entry_quelle"]))
                    p["ein2"] = round(x[0], 2) if x else None
                if not fertig:
                    if p["ein2"]:
                        ab = (p["ein2"] / r["entry"] - 1) * 100
                        r["pruefung"] = {**p, "am": am, "text": "Einstieg bestätigt" if abs(ab) <= tol else "Einstieg prüfen", "abweichung": round(ab, 2)}
                        neu += 1
                    continue
                if r["grund"] == "Notstop":
                    p["aus2"], netto = None, None if not p["ein2"] else (r["exit"] / p["ein2"] - 1) * 100 - r["abzug_pct"]
                else:
                    x = k.kurs_um(key, s.zeit(r["exit_zeit"]), quelle=k.zweite_quelle(r["exit_quelle"]))
                    p["aus2"] = round(x[0], 2) if x else None
                    netto = (p["aus2"] / p["ein2"] - 1) * 100 - r["abzug_pct"] if p["aus2"] and p["ein2"] else None
        except Exception as ex:
            print(f"Nachprüfung {r['symbol']} {r['timestamp']}: {ex}")
            netto = None
        if netto is None:
            if fertig and jetzt - s.zeit(r["exit_zeit"]) > timedelta(days=10):
                r["pruefung"] = {**p, "am": am, "text": "keine zweite Quelle", "abweichung": None, "fertig": True}
            elif p:
                r["pruefung"] = p
            continue
        ab = netto - r["ret_pct"]
        text = "bestätigt" if abs(ab) <= tol and (netto > 0) == (r["ret_pct"] > 0) else "knapp, Quellen uneinig" if abs(ab) <= tol else "Abweichung"
        r["pruefung"] = {**p, "am": am, "text": text, "netto2": round(netto, 2), "abweichung": round(ab, 2), "fertig": True}
        neu += 1
    return neu


# ---------- Datei ----------

def uhrzeit(t):
    """Zeitpunkt in deutscher Zeit ohne Zeitzone (Excel kennt keine)."""
    return None if not t else (s.zeit(t).astimezone(BERLIN) if "+" in t else datetime.fromisoformat(t)).replace(tzinfo=None, microsecond=0)


def zeilen(rows):
    """Eine Zeile je Signal der aktuellen Regeln, neueste zuerst. Prozentwerte als Bruchteile."""
    r_, f = [], lambda x: None if x is None else round(x / 100, 7)
    for n, r in enumerate([r for r in rows if r.get("zentrale")], 1):
        m = s.REGELN[r["zentrale"]]
        status = "fertig" if r.get("ret_pct") is not None else "wartet auf Einstieg" if r.get("entry") is None else "wartet auf Ausstieg" if r.get("ausstieg_ab") else "läuft"
        p, notiz = r.get("pruefung") or {}, [r["notiz"]] if r.get("notiz") else []
        if r.get("regel_seit") and r["regel_seit"] != r.get("kerze_ein"):
            notiz.append(f"Regel schon seit {pd.Timestamp(r['regel_seit']):%d.%m.} an")
        if r.get("regel_ok") is False:
            notiz.append("Signal ergibt sich aus den heutigen Kursen nicht mehr")
        r_.append(dict(nr=n, signal=uhrzeit(r["timestamp"]), regel=m["strategie"], markt=m["markt"], richtung="Kauf" if r["direction"] == "LONG" else "Short",
                       groesse=r.get("groesse_pct", m["groesse"]) / 100, ein_am=uhrzeit(r.get("entry_zeit") or r.get("einstieg_ab")), ein=r.get("entry"),
                       stop=r.get("stop_loss"), status=status, stand=f(r.get("stand_pct")) if status in ("läuft", "wartet auf Ausstieg") else None,
                       aus_am=uhrzeit(r.get("exit_zeit")), aus=r.get("exit"), grund=r.get("grund"), tage=r.get("tage"), brutto=f(r.get("brutto_pct")),
                       abzug=f(r.get("abzug_pct")), pruefung=p.get("text") or ("folgt" if status == "fertig" else None), abweichung=f(p.get("abweichung")),
                       notiz=". ".join(notiz) or None, key=r["zentrale"]))
    return sorted(r_, key=lambda x: (x["signal"], x["nr"]), reverse=True)


def alte_zeilen(rows):
    """Signale des früheren Systems (bis 24.12.2026), doppelte vom selben Tag nur einmal."""
    gesehen, r_ = set(), []
    for r in rows:
        if r.get("zentrale") or "\n" in str(r.get("symbol")):
            continue
        schluessel = (r["symbol"], r["direction"], str(r["timestamp"])[:10])
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        stand = {"win": "ja", "loss": "nein", "timeout": "Zeit abgelaufen"}.get(r.get("outcome"), "offen")
        r_.append(dict(signal=uhrzeit(str(r["timestamp"]).replace("T", " ")[:19]), regel=r.get("strategy") or "Altes System", markt=r["symbol"],
                       richtung="Kauf" if r["direction"] == "LONG" else "Short", ein=r["entry"], stop=r["stop_loss"], ziel=r["target_3"], stand=stand,
                       aus=r.get("exit"), ergebnis=None if r.get("ret_pct") is None else r["ret_pct"] / 100, am=r.get("evaluated")))
    return r_[::-1]


def urteil(b, m):
    if b["pause"]:
        return "PAUSIEREN: deutlich tiefer gefallen als je im Test"
    if b["n"] < 20:
        return f"noch zu wenig Trades ({b['n']} von 20)"
    return "im Rahmen" if b["schnitt"] > 0 else "schwächer als im Test, beobachten"


def schreibe(rows, stand, ziel):
    import xlsxwriter
    wb = xlsxwriter.Workbook(ziel, {"default_date_format": "dd.mm.yyyy hh:mm"})
    wb.set_properties({"title": "Trading-Journal", "comments": "Wird automatisch geschrieben von projects/trading-strategie/trading_journal.py"})
    wb.formats[0].set_font_name("Arial")
    wb.formats[0].set_font_size(10)
    F = lambda **kw: wb.add_format({"font_name": "Arial", "font_size": 10, "valign": "vcenter", **kw})
    titel, grau = F(bold=True, font_size=16), F(font_color="#595959")
    kopfart = dict(bold=True, font_color="#FFFFFF", bg_color="#1F4E46", text_wrap=True, border=1, border_color="#FFFFFF")
    kopf, kopf_r = F(indent=1, **kopfart), F(align="right", **kopfart)
    eingabe = F(font_color="#0000FF", bg_color="#FFFF00", num_format='#,##0 "$"', border=1, border_color="#BFBFBF")
    rand = dict(bottom=1, bottom_color="#D9D9D9")
    fmt = dict(text=F(indent=1, **rand), zeit=F(num_format="dd.mm.yyyy hh:mm", align="left", indent=1, **rand), preis=F(num_format="#,##0.00", **rand),
               p0=F(num_format="0%", **rand), p1=F(num_format="0.0%", **rand), p2=F(num_format="0.00%", **rand), pz=F(num_format='+0.00%;[Red]-0.00%;0.00%', **rand),
               tage=F(num_format="0.0", **rand), komma=F(num_format="0.0", **rand), geld=F(num_format='+#,##0.00 "$";[Red]-#,##0.00 "$";0.00 "$"', **rand),
               ganz=F(num_format="0", **rand), mitte=F(num_format="0", align="center", **rand), fett=F(bold=True, indent=1, **rand), klein=F(num_format="#,##0.00####", **rand))
    links = {"text", "zeit", "fett"}
    gut, schlecht = wb.add_format({"font_color": "#006100", "bg_color": "#C6EFCE"}), wb.add_format({"font_color": "#9C0006", "bg_color": "#FFC7CE"})

    def zelle(ws, z, sp, wert, form):
        if wert is None:
            ws.write_blank(z, sp, None, form)
        elif isinstance(wert, datetime):
            ws.write_datetime(z, sp, wert, form)
        else:
            ws.write(z, sp, wert, form)

    # --- Blatt 1: Signale
    ws = wb.add_worksheet("Signale")
    d = zeilen(rows)
    ws.write(0, 0, "Trading-Journal", titel)
    ws.set_row(0, 24)
    ws.write(1, 0, f"Stand {stand:%d.%m.%Y %H:%M} Uhr. Papierhandel: So wären die Signale ausgegangen, deine echten Trades stehen hier nicht. Keine Anlageberatung.", grau)
    ws.write(2, 0, "Kontogröße für die Spalte „Betrag“ (änderbar):", F())
    ws.write(2, 4, KONTO, eingabe)
    sp = [("Nr.", 5, "nr", "mitte"), ("Signal vom", 17, "signal", "zeit"), ("Regel", 19, "regel", "text"), ("Markt", 18, "markt", "text"), ("Richtung", 10, "richtung", "text"),
          ("Status", 19, "status", "text"), ("Aufgegangen?", 14, None, "fett"), ("Ergebnis nach Kosten", 12, None, "pz"), ("Wirkung aufs Konto", 12, None, "pz"),
          ("Betrag", 11, None, "geld"), ("Zwischen-stand", 11, "stand", "pz"), ("Einstieg am", 17, "ein_am", "zeit"), ("Einstieg", 11, "ein", "preis"),
          ("Notstop", 11, "stop", "preis"), ("Ausstieg am", 17, "aus_am", "zeit"), ("Ausstieg", 11, "aus", "preis"), ("Grund", 15, "grund", "text"),
          ("Dauer in Tagen", 10, "tage", "tage"), ("Ergebnis vor Kosten", 12, "brutto", "pz"), ("Kosten", 9, "abzug", "p2"), ("Größe vom Konto", 11, "groesse", "p0"),
          ("Nachprüfung", 20, "pruefung", "text"), ("Abweichung zweite Quelle", 14, "abweichung", "pz"), ("Notiz", 110, "notiz", "text")]
    for i, (name, breite, _, form) in enumerate(sp):
        ws.write(4, i, name, kopf if form in links else kopf_r)
        ws.set_column(i, i, breite)
    ws.set_row(4, 32)
    erste, letzte = 6, 5 + max(len(d), 1)
    for n, x in enumerate(d):
        z, e = 5 + n, 6 + n
        for i, (_, _, feld, form) in enumerate(sp):
            if feld:
                zelle(ws, z, i, x[feld], fmt[form])
        netto = None if x["brutto"] is None else round(x["brutto"] - x["abzug"], 7)
        ws.write_formula(z, 6, f'=IF(H{e}="","offen",IF(H{e}>0,"ja","nein"))', fmt["fett"], "offen" if netto is None else "ja" if netto > 0 else "nein")
        ws.write_formula(z, 7, f'=IF(S{e}="","",S{e}-T{e})', fmt["pz"], "" if netto is None else netto)
        ws.write_formula(z, 8, f'=IF(H{e}="","",H{e}*U{e})', fmt["pz"], "" if netto is None else netto * x["groesse"])
        ws.write_formula(z, 9, f'=IF(I{e}="","",I{e}*$E$3)', fmt["geld"], "" if netto is None else netto * x["groesse"] * KONTO)
    ws.conditional_format(f"G{erste}:G{letzte}", {"type": "cell", "criteria": "==", "value": '"ja"', "format": gut})
    ws.conditional_format(f"G{erste}:G{letzte}", {"type": "cell", "criteria": "==", "value": '"nein"', "format": schlecht})
    ws.conditional_format(f"V{erste}:V{letzte}", {"type": "text", "criteria": "containing", "value": "Abweichung", "format": schlecht})
    ws.autofilter(4, 0, letzte - 1, len(sp) - 1)
    ws.freeze_panes(5, 1)                    # nur die schmale Nummer fixieren, sonst ist am Handy kein Platz zum Scrollen
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    ws.repeat_rows(4)

    # --- Blatt 2: Auswertung
    ws = wb.add_worksheet("Auswertung")
    ws.write(0, 0, "Auswertung je Regel", titel)
    ws.set_row(0, 24)
    ws.write(1, 0, "Links das Journal, daneben der Test. Ein Urteil lohnt erst ab etwa 20 fertigen Trades je Regel.", grau)
    k2 = [("Regel", 19), ("Markt", 18), ("Signale", 9), ("Fertig", 8), ("Aufgegangen", 13), ("Trefferquote", 12), ("Trefferquote im Test", 13), ("Schnitt je Trade", 11),
          ("Schnitt im Test", 11), ("Trades pro Jahr im Test", 12), ("Wirkung aufs Konto", 12), ("Betrag", 11), ("Tiefster Rückgang der Regel", 14), ("Pause ab diesem Rückgang", 14), ("Urteil", 44)]
    for i, (name, breite) in enumerate(k2):
        ws.write(3, i, name, kopf if i in (0, 1, 14) else kopf_r)
        ws.set_column(i, i, breite)
    ws.set_row(3, 44)
    B = lambda c: f"Signale!${c}${erste}:${c}${letzte}"
    for n, (key, m) in enumerate(s.REGELN.items()):
        z, e, b = 4 + n, 5 + n, s.bilanz(rows, key)
        alle, fertig = sum(x["key"] == key for x in d), [x["brutto"] - x["abzug"] for x in d if x["key"] == key and x["brutto"] is not None]
        bed = f"{B('C')},$A{e},{B('D')},$B{e}"
        ws.write(z, 0, m["strategie"], fmt["text"])
        ws.write(z, 1, m["markt"], fmt["text"])
        ws.write_formula(z, 2, f"=COUNTIFS({bed})", fmt["ganz"], alle)
        ws.write_formula(z, 3, f'=COUNTIFS({bed},{B("F")},"fertig")', fmt["ganz"], len(fertig))
        ws.write_formula(z, 4, f'=COUNTIFS({bed},{B("G")},"ja")', fmt["ganz"], sum(x > 0 for x in fertig))
        ws.write_formula(z, 5, f'=IF(D{e}=0,"",E{e}/D{e})', fmt["p0"], "" if not fertig else sum(x > 0 for x in fertig) / len(fertig))
        ws.write(z, 6, m["t_treffer"] / 100, fmt["p0"])
        ws.write_formula(z, 7, f'=IF(D{e}=0,"",SUMIFS({B("H")},{bed})/D{e})', fmt["pz"], "" if not fertig else float(np.mean(fertig)))
        ws.write(z, 8, m["t_schnitt"] / 100, fmt["pz"])
        ws.write(z, 9, m["t_jahr"], fmt["ganz"] if m["t_jahr"] > 10 else fmt["komma"])
        ws.write_formula(z, 10, f"=SUMIFS({B('I')},{bed})", fmt["pz"], sum(fertig) * m["groesse"] / 100)
        ws.write_formula(z, 11, f"=K{e}*Signale!$E$3", fmt["geld"], sum(fertig) * m["groesse"] / 100 * KONTO)
        ws.write(z, 12, b["tief"] / 100, fmt["p1"])
        ws.write(z, 13, s.PAUSE_AB * m["t_tief"] / 100, fmt["p0"])
        ws.write(z, 14, urteil(b, m), fmt["text"])
    z, e = 4 + len(s.REGELN), 5 + len(s.REGELN)
    fertig = [(x["brutto"] - x["abzug"], x["groesse"]) for x in d if x["brutto"] is not None]
    ws.write(z, 0, "Alle zusammen", fmt["fett"])
    ws.write_blank(z, 1, None, fmt["fett"])
    for i, wert in ((2, len(d)), (3, len(fertig)), (4, sum(a > 0 for a, _ in fertig))):
        ws.write_formula(z, i, f"=SUM({chr(65 + i)}5:{chr(65 + i)}{e - 1})", fmt["ganz"], wert)
    ws.write_formula(z, 5, f'=IF(D{e}=0,"",E{e}/D{e})', fmt["p0"], "" if not fertig else sum(a > 0 for a, _ in fertig) / len(fertig))
    for i in (6, 7, 8, 9, 12, 13, 14):
        ws.write_blank(z, i, None, fmt["text"])
    ws.write_formula(z, 10, f"=SUM(K5:K{e - 1})", fmt["pz"], sum(a * g for a, g in fertig))
    ws.write_formula(z, 11, f"=SUM(L5:L{e - 1})", fmt["geld"], sum(a * g for a, g in fertig) * KONTO)
    ws.conditional_format(4, 14, z, 14, {"type": "text", "criteria": "begins with", "value": "PAUSIEREN", "format": schlecht})
    ws.freeze_panes(4, 1)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)

    # --- Blatt 3: Erklärung
    ws = wb.add_worksheet("Erklärung")
    ws.set_column(0, 0, 26)
    ws.set_column(1, 1, 85)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    ws.write(0, 0, "So liest du das Journal", titel)
    ws.set_row(0, 24)
    texte = [("Wann kommt ein Signal rein?", "Jede Nacht nach US-Börsenschluss rechnet die Cloud die Regeln. Dreht eine Regel, entsteht hier eine Zeile und du bekommst eine Handy-Nachricht zur handelbaren Uhrzeit."),
             ("Einstieg und Ausstieg", "Der erste echte Kurs ab der Uhrzeit, ab der du handeln kannst: 07:00 Uhr, bei Index und Gold nur an Handelstagen. Nicht der Schlusskurs, denn den bekommst du nicht mehr. Bis der Kurs feststeht, heißt der Status „wartet auf Einstieg“."),
             ("Kosten", "Kauf und Verkauf sowie Haltekosten sind abgezogen: Index und Gold 8 % pro Jahr anteilig, Krypto 0,56 % je Trade, Nasdaq-Tagestrend 0,008 % je Trade. Steuern sind nicht abgezogen."),
             ("Aufgegangen?", "ja = nach Kosten im Plus, nein = im Minus, offen = läuft noch."),
             ("Nachprüfung", "Nach dem Ende holt das Skript die Kurse noch einmal aus einer zweiten Quelle und rechnet neu. „bestätigt“ = beide Quellen kommen auf dasselbe Ergebnis (Abweichung höchstens 0,1 bis 0,5 Punkte)."),
             ("Nasdaq-Tagestrend", "Die Signale kommen tagsüber aus TradingView. Hier steht das nachgerechnete Ergebnis mit 2 Minuten Verzug und Notstop. Einzelne Alarme können leicht abweichen."),
             ("Pausieren", "Fällt eine Regel ein Viertel tiefer als je im Test, steht in der Auswertung PAUSIEREN und im Wochenbericht eine Warnung. Dann erst neu prüfen."),
             ("Eigene Notizen", "Nicht in dieser Datei: Sie wird jede Nacht neu geschrieben. Lade dir dafür eine Kopie herunter.")]
    for n, (a, b) in enumerate(texte):
        ws.write(2 + n, 0, a, F(bold=True, valign="top", **rand))
        ws.write(2 + n, 1, b, F(text_wrap=True, valign="top", **rand))
        ws.set_row(2 + n, 15 * (1 + len(b) // 84))
    z = 4 + len(texte)
    ws.write(z, 0, "Die Regeln", F(bold=True, font_size=13))
    regeln = [("Krypto-Trend", "Bitcoin und Ethereum kaufen, wenn der schnelle Durchschnitt (EMA 20) über dem langsamen (EMA 50) liegt und Bitcoin über seinem 200-Tage-Schnitt steht. Sonst raus. Je 5 % vom Konto, Notstop 30 %."),
              ("Index-Rücksetzer", "US100 und US500 kaufen, wenn der Schlusskurs im unteren Fünftel der Tagesspanne liegt. Verkaufen, wenn er im oberen Fünftel liegt. Je 20 % vom Konto, kein Stop."),
              ("Gold-Minen", "Gold halten, solange Goldminen-Aktien besser laufen als Gold selbst (Verhältnis über seinem 50-Tage-Schnitt). 40 % vom Konto, Notstop 6 %."),
              ("Nasdaq-Tagestrend", "US100 am selben Tag mitgehen, wenn der Kurs seine übliche Schwankung verlässt. Raus bei Rückkehr oder zum Börsenschluss. 50 % vom Konto, Notstop 0,8 %.")]
    for n, (a, b) in enumerate(regeln):
        ws.write(z + 1 + n, 0, a, F(bold=True, valign="top", **rand))
        ws.write(z + 1 + n, 1, b, F(text_wrap=True, valign="top", **rand))
        ws.set_row(z + 1 + n, 15 * (1 + len(b) // 84))
    ws.write(z + 6, 0, "Testwerte: Trades 2010 bis 2026 (Krypto ab 2018, Gold ab 2010), Ausführung 07:00 Uhr mit Kosten. Von solchen Testwerten bleibt erfahrungsgemäß etwa ein Drittel.", grau)

    # --- Blatt 4: Signale des alten Systems
    ws = wb.add_worksheet("Alte Signale")
    a = alte_zeilen(rows)
    ws.write(0, 0, "Signale des früheren Systems (7. bis 24.12.2026)", titel)
    ws.set_row(0, 24)
    ws.write(1, 0, "Diese Regeln sind abgeschaltet. Doppelte Signale vom selben Tag stehen einmal da. „ja“ = Ziel vor Stop erreicht, „nein“ = Stop zuerst.", grau)
    k4 = [("Signal vom", 16, "signal", "zeit"), ("Regel", 26, "regel", "text"), ("Markt", 13, "markt", "text"), ("Richtung", 9, "richtung", "text"), ("Einstieg", 13, "ein", "klein"),
          ("Stop", 13, "stop", "klein"), ("Ziel", 13, "ziel", "klein"), ("Aufgegangen?", 15, "stand", "fett"), ("Ausstieg", 13, "aus", "klein"), ("Ergebnis", 11, "ergebnis", "pz"), ("Ausgewertet am", 14, "am", "text")]
    for i, (name, breite, _, form) in enumerate(k4):
        ws.write(3, i, name, kopf if form in links else kopf_r)
        ws.set_column(i, i, breite)
    for n, x in enumerate(a):
        for i, (_, _, feld, form) in enumerate(k4):
            zelle(ws, 4 + n, i, x[feld], fmt[form])
    ws.conditional_format(4, 7, 4 + len(a), 7, {"type": "cell", "criteria": "==", "value": '"ja"', "format": gut})
    ws.conditional_format(4, 7, 4 + len(a), 7, {"type": "cell", "criteria": "==", "value": '"nein"', "format": schlecht})
    ws.autofilter(3, 0, 3 + max(len(a), 1), len(k4) - 1)
    ws.freeze_panes(4, 1)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    wb.close()
    return d, a


def main(jetzt=None, pruefen=True):
    jetzt = jetzt or datetime.now(UTC)
    rows = s.lese_log()
    if pruefen:
        z = json.loads(s.ZUSTAND.read_text(encoding="utf-8")) if s.ZUSTAND.exists() else {}
        if z.get("gold_basis"):
            k.GOLD_BASIS["wert"] = z["gold_basis"]
        print("Nachgeprüft:", pruefe_nach(rows, jetzt))
        s.schreibe_log(rows)
    # nur neu schreiben, wenn sich etwas geändert hat (sonst wächst das Repo mit jedem Lauf)
    z = json.loads(s.ZUSTAND.read_text(encoding="utf-8")) if s.ZUSTAND.exists() else {}
    inhalt = json.dumps([zeilen(rows), alte_zeilen(rows)], default=str) + Path(__file__).read_text(encoding="utf-8")
    kennung = hashlib.sha256(inhalt.encode()).hexdigest()[:16]
    if DATEI.exists() and z.get("journal") == kennung:
        print("Journal unverändert")
        return 0
    d, a = schreibe(rows, jetzt.astimezone(BERLIN), DATEI)
    z["journal"] = kennung
    s.ZUSTAND.write_text(json.dumps(z, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{DATEI.name}: {len(d)} Signale, {len(a)} alte Signale")
    return 0


if __name__ == "__main__":
    sys.exit(main(pruefen="--ohne-pruefung" not in sys.argv))
