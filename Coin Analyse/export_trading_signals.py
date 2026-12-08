#!/usr/bin/env python
"""
Export high-confidence crypto signals as CSV/JSON for trading platform import
Compatible with: TradingView, 3Commas, Cryptohopper, Gunbot, Hummingbot, etc.
"""

import sys
import json
import csv
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, '.')

from engine.analysis.asset_scanner import MultiAssetScanner
from engine.analysis.pattern_recognition import PatternRecognizer
from engine.analysis.signal_consensus import SignalConsensus

def export_signals():
    scanner = MultiAssetScanner()
    recognizer = PatternRecognizer()
    consensus = SignalConsensus(min_confidence=0.75, min_votes=1)

    timeframes = ['15m', '1h']
    market_data = {}

    # Fetch all crypto pairs
    crypto_pairs = scanner.get_crypto_pairs(limit=30)
    altcoin_pairs = scanner.get_altcoin_pairs(limit=40)
    memecoin_pairs = scanner.get_memecoin_pairs(limit=20)
    all_symbols = list(set(crypto_pairs + altcoin_pairs + memecoin_pairs))

    print(f"Fetching {len(all_symbols)} symbols...")
    for symbol in all_symbols:
        try:
            market_data[symbol] = {}
            for tf in timeframes:
                df = scanner.fetch_crypto_ohlcv(symbol, tf, limit=500)
                if not df.empty:
                    market_data[symbol][tf] = df
            if not market_data[symbol]:
                del market_data[symbol]
        except Exception:
            pass

    signals = []
    for symbol, tfs in market_data.items():
        if '1h' not in tfs or '15m' not in tfs:
            continue
        df_1h = tfs['1h']
        if len(df_1h) < 30:
            continue
        patterns = recognizer.find_all_patterns(df_1h)
        signal = consensus.generate_consensus_signal(df_1h, patterns)
        if signal and signal.get('direction') == 'LONG' and signal.get('confidence', 0) >= 0.75:
            signals.append(signal)

    # Sort by confidence desc
    signals.sort(key=lambda s: s.get('confidence', 0), reverse=True)

    # Export CSV (standard format for most platforms)
    csv_path = Path("TRADING_SIGNALS_DEZ_2026.csv")
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'Symbol', 'Direction', 'Entry', 'Stop_Loss', 'Target_1', 'Target_2', 'Target_3',
            'Risk_Pct', 'Reward_Pct', 'Risk_Reward_Ratio', 'Confidence_Pct',
            'Timeframe', 'Patterns', 'Timestamp_UTC'
        ])
        for s in signals:
            entry = s['entry']
            sl = s['stop_loss']
            t1 = s['target_1']
            t2 = s['target_2']
            t3 = s['target_3']
            risk_pct = ((entry - sl) / entry) * 100
            reward_pct = ((t3 - entry) / entry) * 100
            patterns_str = '; '.join([p['type'] for p in s.get('patterns_voted', [])])
            writer.writerow([
                s['symbol'], s['direction'], f"{entry:.8f}", f"{sl:.8f}",
                f"{t1:.8f}", f"{t2:.8f}", f"{t3:.8f}",
                f"{risk_pct:.2f}", f"{reward_pct:.2f}", f"{s['risk_reward_ratio']:.2f}",
                f"{s['confidence']*100:.1f}", s['timeframe'], patterns_str,
                s['timestamp']
            ])
    print("[OK] CSV export: " + str(csv_path.absolute()) + " (" + str(len(signals)) + " signals)")

    # Export JSON (detailed, for custom bots)
    json_path = Path("TRADING_SIGNALS_DEZ_2026.json")
    export_data = {
        'generated': datetime.now(timezone.utc).isoformat(),
        'source': 'Super Trader Engine - Intensive Crypto Analysis',
        'filter': 'LONG only, confidence >= 75%',
        'signals': signals
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, default=str)
    print("[OK] JSON export: " + str(json_path.absolute()))

    # Quick summary
    print("[INFO] Exported " + str(len(signals)) + " high-confidence LONG signals (>=75% confidence)")
    print("[INFO] CSV: TRADING_SIGNALS_DEZ_2026.csv - ready for platform import")
    print("[INFO] JSON: TRADING_SIGNALS_DEZ_2026.json - detailed analysis data")

if __name__ == '__main__':
    export_signals()