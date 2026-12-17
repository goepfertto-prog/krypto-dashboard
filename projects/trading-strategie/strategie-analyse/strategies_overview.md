# Trading Strategien Marktübersicht

Dieses Dokument fasst alle gängigen Trading-Strategien am Finanzmarkt zusammen (Schritt 1 der Nachtschicht-Analyse).

## 1. Trendfolgende Strategien (Trend Following)

### 1.1 Moving Average Crossover (SMA/EMA)
- **Einstieg:** Bei Kreuzung schneller und langsamer gleitender Durchschnitte
- **Logik:** Wenn der kurze Durchschnitt über den langen kreuzt → Kauf-Signal; umgekehrt → Verkaufssignal
- **Typische Parameter:** 50-Tage über 200-Tage (Golden Cross), 20-Tage über 50-Tage

### 1.2 MACD (Moving Average Convergence Divergence)
- **Bestandteile:** Signallinie, Histogramm, MACD-Linie
- **Signale:** Signal-Linien-Crossovers, Histogramm-Divergenzen gegenüber dem Kurs
- **Einsatz:** Erkennung von Trendänderungen und -stärke

### 1.3 Breakout Trading (Donchian Channels / Bollinger Bänder)
- **Donchian Channels:** Hoch- und Tiefs der letzten N Perioden; Einbruch über/unter diese Grenzen
- **Bollinger Bänder:** Preiskanal bei 2 Standardabweichungen vom SMA; Ausbruch bei Berührung der Bänder
- **Strategie:** Kauf bei Oberer Band-Berührung (Breakout) oder Rückprall zur Mitte

### 1.4 Supertrend / ADX Filter
- **Supertrend:** Indikator, der Trendrichtung und -stopps basierend auf ATR und Medianpreis ergibt
- **ADX (Average Directional Index):** Misst Trendstärke (werte > 25 = starker Trend, < 20 = Seitwärtsmarkt)
- **Kombination:** Supertrend für Richtung, ADX für Bestätigung der Trendqualität

## 2. Mean Reversion & Oszillatoren

### 2.1 RSI (Relative Strength Index) Overbought/Oversold
- **Bereich:** 0 bis 100
- **Signale:** Unter 30 = Überverkauft (Kauf), Über 70 = Überkauft (Verkauf)
- **Feinabstimmung:** 20/80 für starke Trends, 30/70 für Seitwärtsmärkte

### 2.2 Bollinger Band Bounce
- **Konzept:** Preis tendiert dazu, zu den Mittellinie (SMA) zurückzukehren nach Berührung der äußeren Bänder
- **Strategie:** Verkauf an Oberer Band, Kauf an Unterer Band; Mittellinie als Take-Profit-Ziel

### 2.3 Stochastik & CCI (Commodity Channel Index)
- **Stochastik:** Vergleicht Schlusskurs mit Kursbereich über N Perioden; Signale bei <20 / >80
- **CCI:** Misst Abweichung vom statistischen Mittelwert; Werte über +100 = Überkauft, unter -100 = Überverkauft
- **Einsatz:** Kurzfristige Wendepunkt-Erkennung

## 3. Momentum & Breakout

### 3.1 High-Momentum / Relative Strength vs. S&P500
- **Konzept:** Kauf von Assets mit stärkster relativer Performance gegenüber dem Markt
- **Umsetzung:** Ranking von Assets nach 1-Monats-, 3-Monats- und 1-Jahres-Rendite
- **Sektor-Rotation:** Rotation in stärkste Sektoren des Marktes

### 3.2 Volatilitäts-Breakout (ATR-basiert)
- **ATR (Average True Range):** Misst durchschnittliche True-Range-Bewegung
- **Strategie:** Einstieg bei Kursbewegung über N-ATR von Eröffnungspreis oder vorherigem Hoch/Tief
- **Stop-Loss:** Oft unterhalb des Breakout-Preises bei ATR-mäßiger Bewegung platziert

## 4. Orderflow & Market Microstructure

### 4.1 Orderbook Imbalance / Bid-Ask Spread Trading
- **Messung:** Verhältnis von Kauf- zu Verkaufsorders im Orderbuch
- **Strategie:** Überwiegt der Kauf-Druck, Long-Eintritt; überwiegt Verkaufsdruck, Short-Eintritt
- **Execution:** Oft bei futures und hochliquiden Aktien

### 4.2 Liquidity Sweeps / Stop Hunting
- **Konzept:** Märkte bewegen oft zu klaren Liquiditätszonen (Previous Highs/Lows) um Stop-Losses zu jagen
- **Erkennung:** Durchbrechen von Highs/Lows followed von schnellem Rückzieher
- **Einstieg:** Nach Rückprall vom gesichteten Liquiditätslevel

## 5. Fundamentale & Makro-Strategien

### 5.1 Earnings Momentum / Post-Earnings Announcement Drift (PEAD)
- **Phänomen:** Aktien neigen dazu, sich nach Quartalszahlen in Richtung der Überraschung zu bewegen (Drift)
- **Strategie:** Kauf nach positiven Überraschungen, Verkauf nach negativen
- **Haltedauer:** Meist 1-4 Wochen nach Veröffentlichung

### 5.2 Macro Economic Release Trading (CPI, NFP, Zinsentscheide)
- **Katalysatoren:** Verbraucherpreisindex, Non-Farm Payrolls, Zinsentscheide notenbanken
- **Volatilität:** Massive Kursbewegungen in Minuten nach Veröffentlichung
- **Herausforderung:** Slippage, Gap-Risiko, Ausführungsprobleme

### 5.3 DCF & Value Investing (Buffett-Style)
- **Basis:** Diskontierter Cashflow-Modell zur Berechnung des inneren Wertes
- **Ansatz:** Langfristiger Kauf vonUnternehmen unter intrinsischem Wert mit starken Wettbewerbsvorteilen
- **Haltedauer:** Jahre bis Jahrzehnte (kein aktives Trading)

## 6. Options-Strategien

### 6.1 Covered Call
- **Konzept:** Eigenbestand von Aktien + Verkauf von Call-Option auf gleiche Menge
- **Ertrag:** Prämieneinnahmen aus Optionen-Verkauf
- **Risiko:** Teilweise Teilung des Aufwärtspotenzials der Aktie

### 6.2 Protective Put
- **Konzept:** Kauf von Put-Option als Versicherung für bestehende Aktienposition
- **Ertrag:** Begrenzung des Abwärtsrisikos
- **Nutzen:** Portfolio-Schutz bei gleichzeitiger Teilhabe am Aufwärtspotenzial

### 6.3 Iron Condor
- **Konzept:** Simultaner Verkauf von Call- und Put-Spread mit unterschiedlichen Strike-Preisen
- **Ertrag:** Prämieneinnahmen bei seitwärtsbewegung des Basiswerts
- **Risiko:** Begrenztes Maximum-Verlust bei starken Kursbewegungen in eine Richtung

### 6.4 Straddle / Strangle
- **Long Straddle:** Kauf von Call und Put mit gleichen Strike und Fälligkeit; profitiert von starken Schwankungen in jede Richtung
- **Long Strangle:** Kauf von Out-of-the-Money Call und Put; günstigerer Einstieg bei erwarteter hoher Volatilität
- **Einsatz:** Um erwartete Ereignis-Risiken (Earnings, News) abzusichern

### 6.5 Butterfly / Condor
- **Butterfly:** Verkauf von einem ATM-Straddle + Kauf von zwei OTM-Optionen (Schmaler Bereich)
- **Condor:** Ähnlich wie Butterfly, aber mit weiter auseinanderliegenden Streaks
- **Ertrag:** Höchstes bei seitwärtsbewegung; begrenztes Risiko

### 6.6 Calendar Spread / Diagonal Spread
- **Calendar Spread:** Kauf einer Longer-Term-Option + Verkauf einer Short-Term-Option gleicher Strike
- **Diagonal Spread:** Verschiedene Strikes + verschiedene Fälligkeiten
- **Nutzen:** Von Zeitverfall (Theta) und volatilitätsveränderungen profitieren

## 7. Volatilitäts- & Arbitrage-Strategien

### 7.1 Long Vol / Short Vol
- **Long Vol:** Kauf von VIX-Optionen, Volatility-ETPs (VXX, UVXY); profitiert von steigender Marktvolatilität
- **Short Vol:** Verkauf von VIX-Optionen, Write von Volatility-ETPs; profitiert von ruhenden Märkten
- **Risiko:** Short Vol kann bei Marktkrachs extrem hohe Verluste verursachen

### 7.2 Pair Trading / Statistical Arbitrage
- **Konzept:** Simultaner Kauf und Verkauf von korrelierten Paaren (z.B. Brent/WTI, Gold/Silver)
- **Einstieg:** Wenn die Preisrelation (Spread) von ihrem historischen Durchschnitt abweicht
- **Ausgang:** Wenn sich die Relation wieder annähert (Mean Reversion des Spreads)

### 7.3 Basis Arbitrage
- **Konzept:** Ausnutzung von Preisunterschied zwischen Spot- und Futures-Markt oder zwischen verschiedenen Börsen
- **Beispiel:** Crypto-Arbitrage zwischen verschiedenen Exchanges
- **Herausforderung:** Ausführungszeit und Gebühren fressen oft den Spread auf

### 7.4 Index Arbitrage
- **Konzept:** Simultanes Handeln von Index-Futures und den zugrundeliegenden Aktien
- **Ausführung:** Hochfrequenz-Algorithmen korrigieren Preisunterschiede in Echtzeit

## 8. Carry Trade & Zinsdifferential

### 8.1 Carry Trade
- **Konzept:** Leihen in Währung mit niedrigem Zins und Investieren in Währung mit hohem Zins
- **Beispiel:** JPY (niedrig) in AUD oder NZD (höher) investieren
- **Ertrag:** Zinsdifferential plus/kurssteigerndes Währungspaar
- **Risiko:** Währungskurse können Zinsvorteile überkompensieren

### 8.2 Roll Down / Roll Down Strategy
- **Konzept:** Bei Laufzeitverlauf von Futures von Contango in Backwardation profitieren
- **Umsetzung:** Frühzeitiger Verkauf von Nearby-Futures, Kauf von Laterals
- **Einsatz:** Rohöl, natürlicher Gas, andere Commodity-Futures

## 9. High-Frequency & Day Trading

### 9.1 Pivot Point Trading
- **Konzept:** Tages-Pivot-Punkte (Hoch + Tief + Schlusskurs von Vortag) als Unterstützung/Resistenz
- **Berechnung:** Pivot = (Hoch + Tief + Schluss)/3; Unterstützung/Resistenz daraus abgeleitet
- **Tagestrading:** Einstiege an Pivot-Levels mit enge Stop-Losses

### 9.2 VWAP (Volume Weighted Average Price)
- **Konzept:** Durchschnittspreis basierend auf Volumen; zeigt "fair value" des Tages
- **Strategie:** Daytrader zielen auf VWAP; Kauf unter VWAP, Verkauf über VWAP
- **Anpassung:** VWAP reset sich jeden Tag neu

### 9.3 TWAP (Time Weighted Average Price)
- **Konzept:** Orders über Zeit streuen, um Markteinfluss zu minimieren
- **Einsatz:** Große Positionen ohne Kursbeeinträchtigung ausführen
- **Verbindung:** Oft institutionell, aber auch für erfahrene Daytrader nutzbar

## 10. Sentiment & Psychology-basiert

### 10.1 Sentiment-Indicator-Handel
- **Put/Call Ratio:** Verhältnis von Put- zu Call-Optionen; Extreme können Wendepunkte signalisieren
- **AAII Sentiment:** Umfragedaten von Anlegern; Überoptimismus = Gegenbewegung wahrscheinlicher
- **Fear & Greed Index:** Messung der Marktstimmung auf Skala von 0 (Extreme Fear) bis 100 (Extreme Greed)

### 10.2 Seasonal Strategien
- **Sell in May:** Historische Unterperformance der Sommermonate
- **Januar-Effekt:** Überdurchschnittliche Januar-Renditen an US-Aktienmärkten
- **Calendar Effects:** Feiertage, Quartalsenden, Expiration Days beeinflussen Kursbewegungen