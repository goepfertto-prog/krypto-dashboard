#!/usr/bin/env python
"""
Intensive Altcoin & Memecoin Analysis Script
Scans all altcoins and memecoins on Binance, filters for high-confidence LONG setups,
and generates professional reports following the user templates.
"""

import sys
from pathlib import Path
import logging
from datetime import datetime

sys.path.insert(0, '.')

from engine.analysis.asset_scanner import MultiAssetScanner
from engine.analysis.pattern_recognition import PatternRecognizer
from engine.analysis.signal_consensus import SignalConsensus
from engine.analysis.coin_analyzer import CoinAnalyzer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    logger.info("=" * 80)
    logger.info("🚀 STARTING INTENSIVE CRYPTO-ONLY ANALYSIS (ALTCOINS & MEMECOINS)")
    logger.info("=" * 80)

    scanner = MultiAssetScanner()
    recognizer = PatternRecognizer()
    consensus = SignalConsensus(min_confidence=0.75, min_votes=1)
    analyzer = CoinAnalyzer()

    # 1. Fetch market data for CRYPTO only (Top crypto + Altcoins + Memecoins)
    timeframes = ['15m', '1h']

    # We explicitly scan CRYPTO asset class
    logger.info("Fetching crypto asset data from Binance...")
    market_data = {}

    # Standard crypto top 30
    crypto_pairs = scanner.get_crypto_pairs(limit=30)
    # Extended altcoins
    altcoin_pairs = scanner.get_altcoin_pairs(limit=40)
    # Memecoins
    memecoin_pairs = scanner.get_memecoin_pairs(limit=20)

    all_symbols = list(set(crypto_pairs + altcoin_pairs + memecoin_pairs))
    logger.info(f"Total unique crypto symbols to scan: {len(all_symbols)}")

    for symbol in all_symbols:
        try:
            market_data[symbol] = {}
            for tf in timeframes:
                df = scanner.fetch_crypto_ohlcv(symbol, tf, limit=500)
                if not df.empty:
                    market_data[symbol][tf] = df
            if not market_data[symbol]:
                del market_data[symbol]
        except Exception as e:
            logger.warning(f"Failed fetching {symbol}: {e}")

    logger.info(f"Successfully fetched data for {len(market_data)} symbols.")

    # 2. Process patterns and generate consensus signals
    altcoin_reports = []
    memecoin_reports = []

    meme_symbols_set = set(memecoin_pairs)

    for symbol, tfs in market_data.items():
        if '1h' not in tfs or '15m' not in tfs:
            continue

        df_1h = tfs['1h']
        df_15m = tfs['15m']

        if len(df_1h) < 30:
            continue

        patterns = recognizer.find_all_patterns(df_1h)
        signal = consensus.generate_consensus_signal(df_1h, patterns)

        if signal and signal.get('direction') == 'LONG' and signal.get('confidence', 0) >= 0.75:
            is_meme = symbol in meme_symbols_set or any(m in symbol for m in ['PEPE', 'SHIB', 'FLOKI', 'BONK', 'WIF', 'BOME', 'TURBO', 'MYRO', 'POPCAT', 'SLERF'])

            report = analyzer.generate_coin_report(symbol, df_1h, df_15m, signal, is_memecoin=is_meme)

            if is_meme:
                memecoin_reports.append((signal.get('confidence', 0), symbol, report))
                logger.info(f"  🐕 MEMECOIN HIGH-CONVICTION SIGNAL: {symbol} (Conf: {signal.get('confidence', 0)*100:.1f}%)")
            else:
                altcoin_reports.append((signal.get('confidence', 0), symbol, report))
                logger.info(f"  📈 ALTCOIN HIGH-CONVICTION SIGNAL: {symbol} (Conf: {signal.get('confidence', 0)*100:.1f}%)")

    # Sort by confidence descending
    altcoin_reports.sort(key=lambda x: x[0], reverse=True)
    memecoin_reports.sort(key=lambda x: x[0], reverse=True)

    # 3. Write outputs to Markdown files
    altcoin_md_path = Path("ALTCOIN_ANALYSE_DEZ_2026.md")
    memecoin_md_path = Path("MEMECOIN_ANALYSE_DEZ_2026.md")

    # Delete old rejected mixed file if exists
    old_mixed = Path("AKTIENANALYSE_COINS_DEZ_2026.md")
    if old_mixed.exists():
        old_mixed.unlink()
        logger.info("Removed old mixed report AKTIENANALYSE_COINS_DEZ_2026.md")

    # Write Altcoins report
    altcoin_content = f"""# 📈 INTENSIVE ALTCOIN ANALYSE - DEZEMBER 2026
**Erstellungsdatum:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}
**Fokus:** High-Conviction Altcoins (LONG Signale mit Konfidenz >= 75%)
**Datenquelle:** Binance Live Orderbuch & OHLCV (Multi-Timeframe 15m/1h)

---
"""
    if altcoin_reports:
        for _, sym, rep in altcoin_reports:
            altcoin_content += f"\n\n---\n\n{rep}"
    else:
        altcoin_content += "\n\n*Aktuell keine Altcoins mit ausreichender Long-Konfidenz im Scan gefunden.*\n"

    altcoin_md_path.write_text(altcoin_content, encoding='utf-8')
    logger.info(f"Written Altcoin report to {altcoin_md_path.absolute()} ({len(altcoin_reports)} coins)")

    # Write Memecoins report
    memecoin_content = f"""# 🐕 INTENSIVE MEMECOIN MASTERCLASS ANALYSE - DEZEMBER 2026
**Erstellungsdatum:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}
**Fokus:** Top Memecoins mit viraler Dynamik & technischem Ausbruch (Konfidenz >= 75%)
**Datenquelle:** Binance & On-Chain Proxy Scanner

---
"""
    if memecoin_reports:
        for _, sym, rep in memecoin_reports:
            memecoin_content += f"\n\n---\n\n{rep}"
    else:
        memecoin_content += "\n\n*Aktuell keine Memecoins mit ausreichender Long-Konfidenz im Scan gefunden.*\n"

    memecoin_md_path.write_text(memecoin_content, encoding='utf-8')
    logger.info(f"Written Memecoin report to {memecoin_md_path.absolute()} ({len(memecoin_reports)} coins)")

    logger.info("=" * 80)
    logger.info("✅ INTENSIVE CRYPTO ANALYSIS COMPLETE!")
    logger.info(f"   - Altcoin Reports: {len(altcoin_reports)} coins -> {altcoin_md_path}")
    logger.info(f"   - Memecoin Reports: {len(memecoin_reports)} coins -> {memecoin_md_path}")
    logger.info("=" * 80)

if __name__ == '__main__':
    main()
