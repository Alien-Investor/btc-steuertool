"""Parser für manuelle Verkäufe (manual_sales.csv).

Für private BTC-Verkäufe (z.B. Peer-to-Peer) die in keiner Broker-CSV auftauchen.

Format (UTF-8, Komma-getrennt, Spalte no_kyc optional):
    date,btc_amount,eur_amount,note,no_kyc
    2026-01-18,0.02222222,2000.00,P2P Verkauf,
    2026-02-10,0.00500000,450.00,Verkauf aus noKYC-Bestand,ja

- date: YYYY-MM-DD (wird als 12:00 UTC interpretiert)
- btc_amount: BTC verkauft (positiv)
- eur_amount: EUR erhalten (netto, ohne zusätzliche Gebühren)
- note: Freitext
- no_kyc: "ja" → Verkauf konsumiert den noKYC-FiFo-Pool und
  erscheint NUR im internen Report, nicht in den Finanzamt-Dokumenten.
  Leer, fehlend oder "nein" → normaler KYC-Verkauf. Sagt die Notiz noKYC, muss die Spalte
  gefüllt sein, anderes als ja/nein bricht ab (Audit v1.7, r3a-1).
- wallet (optional): eigene Wallet, aus der verkauft wurde — Dateiname des
  BitBox-Exports ohne .csv (z.B. wallet1). Leer → ergibt sich aus dem
  passenden Abgang der Wallet; ohne Abgang wird aus Beständen ohne bekannten
  Verwahrort bedient (walletbezogenes FiFo, BMF Rn. 62).
"""
from __future__ import annotations
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..models import Transaction, TxType, ANY_WALLET
from . import validate_header, read_rows, amount, parse_flag, is_nokyc_name, is_nokyc_account, warn_fmt, LINE_KEY

LABEL = "manual_sales.csv"
_KNOWN_COLUMNS = {"date", "btc_amount", "eur_amount", "note", "no_kyc", "wallet"}
# Die Schwesterdatei manual_buys.csv nutzt 'kyc' mit UMGEKEHRTER Bedeutung —
# der wahrscheinlichste Tippfehler, und er scheitert Richtung Offenlegung.
_COLUMN_HINTS = {
    "kyc": "hier heisst die Spalte 'no_kyc' und hat die UMGEKEHRTE Bedeutung: "
           "no_kyc=ja bedeutet noKYC-Verkauf",
}


def parse(filepath: Path) -> list[Transaction]:
    transactions = []
    rows, header = read_rows(filepath, label=LABEL)
    validate_header(header, _KNOWN_COLUMNS, LABEL, _COLUMN_HINTS)
    for row in rows:
        tx = _parse_row(row, row[LINE_KEY])
        if tx is not None:
            transactions.append(tx)
            if parse_flag(row, "no_kyc", label=LABEL) is None and is_nokyc_account(row.get("note", "")):
                # KYC-Bestand darf dort verkauft werden: melden, nicht abbrechen (Audit v1.7, r4a-3)
                warn_fmt("manual_sales.csv Zeile {line}: Die Notiz nennt eine noKYC-Plattform, die Spalte no_kyc ist leer. Der "
                         "Verkauf zählt als KYC und steht im Steuerreport. Falls das nicht stimmt, no_kyc auf „ja“ setzen.",
                         internal=True, line=row[LINE_KEY])
    return transactions


def _parse_row(row: dict, line: int) -> Transaction | None:
    date_str = row.get("date", "")
    btc_str = row.get("btc_amount", "")
    eur_str = row.get("eur_amount", "")

    if not date_str and not btc_str and not eur_str:
        return None  # komplett leere Zeile (z.B. Leerzeile am Dateiende)
    if not date_str or not btc_str or not eur_str:
        # Teilweise gefüllte Zeile NICHT still überspringen — fehlender Verkauf = falscher Report
        raise ValueError(
            f"manual_sales.csv Zeile {line}: Pflichtfeld fehlt "
            f"(date='{date_str}', btc_amount='{btc_str}', eur_amount='{eur_str}')"
        )

    try:
        date = datetime.strptime(date_str, "%Y-%m-%d").replace(
            hour=12, tzinfo=timezone.utc
        )
    except ValueError as e:
        raise ValueError(f"manual_sales.csv Zeile {line}: ungültiges Datum — {e}") from e
    btc_amount = amount(row, "btc_amount", label=LABEL, filename="")
    eur_amount = amount(row, "eur_amount", label=LABEL, filename="")

    note = row.get("note", "") or "Manueller Verkauf"
    eur_price_per_btc = eur_amount / btc_amount if btc_amount else Decimal("0")
    no_kyc = parse_flag(row, "no_kyc", label=LABEL)
    if no_kyc is None and is_nokyc_name(note):
        raise ValueError(
            f"manual_sales.csv Zeile {line}: Die Notiz sagt noKYC, die Spalte no_kyc ist aber leer oder fehlt, der Verkauf "
            f"stünde im Steuerreport. Bitte in der Spalte no_kyc (Kopfzeile) „ja“ (aus dem noKYC-Bestand) oder „nein“ eintragen."
        )

    return Transaction(
        date=date,
        type=TxType.SELL,
        btc_amount=btc_amount,
        eur_amount=eur_amount,
        eur_price_per_btc=eur_price_per_btc,
        fee_eur=Decimal("0"),
        source="manual",
        tx_id=f"manual-{date_str}-{btc_str}",
        note=note,
        no_kyc=bool(no_kyc),
        # Verkauf aus einer eigenen Wallet: welche, ergibt sich aus dem passenden
        # Abgang (transfer_matching); ohne Gegenstück walletübergreifend.
        # Spalte wallet (optional): eigene Wallet, aus der verkauft wurde —
        # aufgelöst in main._resolve_manual_wallets. Leer → ergibt sich aus dem
        # passenden Abgang (transfer_matching), sonst walletübergreifend.
        wallet=row.get("wallet", "") or ANY_WALLET,
        direct=True,
    )
