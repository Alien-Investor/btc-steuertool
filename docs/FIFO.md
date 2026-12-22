# BTC Steuertool — FiFo-Engine und Zuordnung der Überträge

Ausgelagert aus `CLAUDE.md` (22.12.2026), Wortlaut unverändert. Vor jeder Arbeit an `fifo_engine.py`, `transfer_matching.py` oder `wallet_report.py` lesen.

## FiFo-Engine (`fifo_engine.py`)

`run_engine(transactions)` in `main.py` ist der einzige Start (CLI und GUI-Bootstrap). Sie hängt einen
Vergleichslauf `mode="global"` an (alte Rechnung, nur für `wallet_abgleich_intern_JJJJ.txt`).

1. Jeder `BUY` erzeugt ein Lot in seiner Wallet: `cost_per_btc = (eur_amount + fee_eur) / btc_amount`.
2. Veräußerung (`SELL`, Gebühr, `GIFT_OUT`) verbraucht die ältesten Lots **der eigenen Wallet**.
3. Steuerfreiheit per Kalenderdatum Europe/Berlin (§§ 187/188 BGB, Jahrestag; 29.02. → 28.02.),
   nicht `> 365 Tage`. `gain = (net_sell_price_per_btc − cost_per_btc) × Menge`.
4. `fee_btc > 0`: Veräußerung des Gebührenanteils zum Tagesschlusskurs (`engine.fee_results`, zählt in
   Freigrenze), aus der sendenden Wallet; beim Kauf (Bisq) aus dem eigenen Lot. Ohne Kurs Warnung.
5. `GIFT_OUT`: Bestandsabgang, Gewinn 0 (`engine.gift_results`).

## Zuordnung und Umbuchung (aus „Walletbezogenes FiFo — Regeln“)

- **Zuordnung** (`transfer_matching`): Stufe 0 `transfer_zuordnung.csv`, 1 gleiche TX-ID, 1b Kauf mit
  Spalte `wallet`, 2 Betrag (mit/ohne Gebühr) im Fenster ±48 h beidseitig (Lieferung bis 30 Tage).
  Mehrdeutig über verschiedene Wallets → nicht verbinden, Warnung. Verbindungen: TRANSFER, LIEFERUNG
  (Direktkauf → Eingang, es wandert **das Lot dieses Kaufs**, zeitlich nächster Kauf), VERKAUF
  (Abgang → Direktverkauf, verhindert Doppelverbrauch).
- **Umbuchung zweiphasig:** Lots verlassen die Quelle beim Abgang, kommen beim Eingang an, werden nach
  **Anschaffungsdatum** einsortiert. Unterwegs zählen sie zum 31.12. zur Ziel-Wallet.
- **Ohne Gegenstück:** Abgang → Wallet „extern“ (Warnung, keine Veräußerung). Eingang → holt FiFo aus
  „extern“, Rest ohne Anschaffungsdaten (keine erfundenen Lots). Verkauf ohne Wallet und ohne Abgang →
  nur aus Beständen ohne bekannten Verwahrort (extern, nicht gelieferte Direktkäufe).
- **Datumslose manual-Zeilen** (12:00 UTC): verbundener Verkauf frühestens beim Abgang, Kauf zur früheren
  Lieferung — nur innerhalb des Kalendertags.
