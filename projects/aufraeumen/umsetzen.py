"""Setzt den Aufräumplan (CLAUDE.md in diesem Ordner) um. Nichts wird gelöscht:
Archiv-Einträge wandern nach _archiv/2026-12-17/<alter Pfad>, Umzüge per git mv bzw. Verschieben.
Aufruf aus dem Projektordner: python projects/aufraeumen/umsetzen.py
"""
import glob
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIV = ROOT / "_archiv" / "2026-12-17"
log = []


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def tracked(rel):
    return bool(git("ls-files", "--", rel).stdout.strip())


def archivieren(rel):
    src = ROOT / rel
    if not src.exists():
        log.append(f"fehlt (übersprungen): {rel}")
        return
    if tracked(rel):
        git("rm", "-r", "-q", "--cached", "--", rel)
    dst = ARCHIV / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    log.append(f"archiviert: {rel}")


def umziehen(rel, ziel):
    src, dst = ROOT / rel, ROOT / ziel
    if not src.exists():
        log.append(f"fehlt (übersprungen): {rel}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if tracked(rel):
        # erst Ungetracktes mitnehmen geht nur per Dateisystem; daher: physisch verschieben + Index nachziehen
        git("rm", "-r", "-q", "--cached", "--", rel)
        shutil.move(str(src), str(dst))
        git("add", "--", ziel)
    else:
        shutil.move(str(src), str(dst))
    log.append(f"verschoben: {rel} -> {ziel}")


# --- A: Wegwerf-Dateien Hauptordner
A = ["analyze_html.py", "bisect_js.py", "check_api_tmp.py", "check_chars.py", "check_chart_sizes.py",
     "check_esc.py", "check_html.py", "check_js_content.py", "check_js_tmp.js", "check_js_tmp.py",
     "check_todos.py", "debug_dashboard.py", "debug_players.js", "debug_scanner.py", "debug_scanner2.py",
     "explore_data.py", "fix_world_chart.py", "get_ip.py", "reextract_js.py", "search_html.py",
     "test_patterns.py", "extreme_backtest.py", "verify_dashboard.js", "api_response.json",
     "rendered_dom.html", "rendered_dom2.html", "edge_err.txt", "refresh_check.json", "signal_log.jsonl",
     "TRADING_SIGNALS_DEZ_2026.json", "dashboard_server.py", "node_modules", "projects/trader_engine.log"]
A += [Path(p).name for p in glob.glob(str(ROOT / "*.log"))]

# --- B: Debug/Test-Skripte Dashboard (tests/ bleibt)
D = "projects/dashboard/html_and_server/"
B = [D + Path(p).name for p in glob.glob(str(ROOT / D / "debug_*.py"))]
B += [D + Path(p).name for p in glob.glob(str(ROOT / D / "test_*.py"))]
B += [D + "final_validation.py", D + "a_check.json"]

# --- C: doppelte/alte Ordner und Dateien
C = ["engine", "legacy", "projects/engine/legacy", "buffettfund", "shared", "scripts", "unrelated", "docs",
     "continuous_scanner.py", "start_signal_scanner.bat", "register_task.ps1", "PROJECT_STATE.md",
     "MORGEN.md", "Dashboard_Links.txt", "projects/trading-strategy",
     "projects/engine/core_engine/signal_log.backup_20261217.jsonl"]

# --- E + Rest aus D: alter Workflow und seine Dateien
E = [".github/workflows/crypto-dashboard.yml", "config.env", "requirements.txt"]

# Coin Analyse: alte Skripte/Exporte ins Archiv, Analysen nach projects/krypto-analyse
CA = "Coin Analyse/"
CA_ALT = ["export_trading_signals.py", "run_intensive_crypto_analysis.py", "dashboard_server.py",
          "crypto_dashboard.html", "crypto_dashboard_v2.html", "signal_log.jsonl", "TRADING_SIGNALS_DEZ_2026.csv",
          "TRADING_SIGNALS_DEZ_2026.json", "PROJECT_STATE.md", "__pycache__"]

if __name__ == "__main__":
    ARCHIV.mkdir(parents=True, exist_ok=True)
    for rel in A + B + C + E + [CA + n for n in CA_ALT]:
        archivieren(rel)
    umziehen("Coin Analyse", "projects/krypto-analyse")
    umziehen("strategyanalyst", "projects/trading-strategie/strategie-analyse")
    umziehen("register_aktien_update_task.ps1", "projects/depot-daten/register_aktien_update_task.ps1")
    (ARCHIV / "AUFRAEUM_LOG.txt").write_text("\n".join(log), encoding="utf-8")
    print("\n".join(log))
