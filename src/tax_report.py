"""Generierung des Steuerreports (Text + CSV) aus FiFo-Ergebnissen."""
from __future__ import annotations
import csv
# datetime wird hier nicht mehr gebraucht: die Bestandsliste haengt seit SA2-14
# am Berichtsjahr, nicht mehr an date.today()
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .models import Transaction, TxType, SellResult, Lot, DisposalKind, de_date, own_wallet, WALLET_KINDS
from . import btc_prices
from .parsers import _sanitize as _note   # Notizen im internen Report: keine Zeilenumbrüche/Trennlinien (Audit C2)
from .wallet_report import label as wallet_label, move_table, lots_by_wallet

CENT = Decimal("0.01")
SATOSHI_8 = Decimal("0.00000001")

# Freigrenze private Veräußerungsgeschäfte (§ 23 EStG)
FREIGRENZE = {2023: Decimal("600"), 2024: Decimal("1000")}
FREIGRENZE_DEFAULT_AB_2024 = Decimal("1000")
FREIGRENZE_DEFAULT_BIS_2023 = Decimal("600")


# Ab dem Steuerjahr 2026 fragt die Anlage SO auch nach den Veräußerungspreisen außerhalb der
# Jahresfrist. Vordruckmuster 2026, Zeile 49: „Nur bei Eintragungen in den Zeilen 44 bis 48“; die
# ELSTER-Hilfe 2026 bittet „zur Vermeidung von Rückfragen“ ohne diese Bedingung darum, für alle Kryptowerte.
LONG_TERM_PROCEEDS_SINCE = 2026
_LONG_TERM_NOTE = {
    2026: ("Anlage SO 2026, Zeile 49, hier nur Bitcoin. Laut Vordruck nur bei Eintragungen",
           "in den Zeilen 44 bis 48, die ELSTER-Hilfe nennt diese Bedingung nicht"),
}


def long_term_proceeds_lines(year, disposals, fmt, scope: str = "") -> list[str]:
    """Summe der Veräußerungspreise (vor Gebühren) für Einheiten nach Ablauf der Jahresfrist,
    Verkäufe und Gebühren in BTC. Leer vor 2026 und ohne Veräußerung im Jahr."""
    if not year or year < LONG_TERM_PROCEEDS_SINCE or not disposals:
        return []
    total = sum((_r(sr.proceeds_tax_free_eur) for sr in disposals), Decimal("0"))
    note = _LONG_TERM_NOTE.get(year, ("Angabe für die Anlage SO, hier nur Bitcoin. Zeile und Bedingungen",
                                      "stehen im Vordruck des Jahres"))
    lines = [f"  Veräußerungspreise außerhalb der Jahresfrist{scope}: {fmt(total)}", f"    ({note[0]}", f"    {note[1]})"]
    if any(sr.unmatched_btc > 0 or not sr.is_priced for sr in disposals):
        lines.append("    ohne Mengen ohne Anschaffungsdaten und ohne Gebühren ohne Tageskurs")
    return lines


def _r(val) -> Decimal:
    # Decimal(str(val)) statt val.quantize(): leere Summen liefern int 0,
    # das kein quantize() kennt (siehe SellResult-Aggregate in models.py).
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


def _signed(val) -> str:
    """Betrag mit erzwungenem Vorzeichen — der einzige Weg für Gewinn/Verlust.

    Handgebaute Vorzeichen (`'+' if v >= 0 else ''`) erzeugten bei negativer
    Null die Ausgabe `+-0.00`: Decimal("-0.000") ist >= 0, rundet aber auf
    -0.00. Reines `:+,.2f` behebt nur die Hälfte — es liefert dann `-0.00`,
    also „minus null Euro" in einem Steuerdokument. Deshalb wird die Null hier
    zusätzlich auf ihr positives Vorzeichen normalisiert.
    """
    r = _r(val)
    if r == 0:
        r = abs(r)
    return f"{r:+,.2f}"


def _freigrenze(year: int) -> Decimal:
    if year >= 2024:
        return FREIGRENZE_DEFAULT_AB_2024
    return FREIGRENZE.get(year, FREIGRENZE_DEFAULT_BIS_2023)


def _src_label(source: str) -> str:
    """Quellenangabe für die offiziellen Dokumente. Wallet-Namen sind private
    Labels aus der Dateiablage des Nutzers und gehören nicht in ein Dokument, das
    unter Klarnamen ans Finanzamt geht (vgl. Datenquellen im Nachweis) — Broker
    bleiben Broker."""
    own = own_wallet(source)
    return f"{WALLET_KINDS[own[0]]}-Wallet" if own else source


def _cost_sum(sr: SellResult) -> Decimal:
    return sum((_r(m.cost_per_btc * m.btc_used) for m in sr.matches), Decimal("0"))


def _fee_status(sr: SellResult) -> str:
    """Kurzstatus eines Gebühren-Abgangs für die Tabellenzeile."""
    if sr.unmatched_btc > 0:
        return "NICHT ZUGEORDNET"
    if not sr.is_priced:
        return "OHNE KURS"
    if all(m.is_tax_free for m in sr.matches):
        return "steuerfrei"
    if not any(m.is_tax_free for m in sr.matches):
        days = min(m.holding_days for m in sr.matches)
        return f"{days} Tage"
    return "gemischt"


def _fee_table(fees: list[SellResult], show_wallet: bool, labels: dict | None = None) -> list[str]:
    """Tabelle der Gebühren-Abgänge (eine Zeile je Gebühr, Lots aggregiert —
    die Lot-Aufschlüsselung steht in verkaeufe_*.csv bzw. im Nachweis)."""
    lines = []
    lines.append(f"  {'Datum':<12} {'Quelle':<14} {'Gebühr BTC':>12} {'Kurs EUR/BTC':>13} {'Erlös':>9} {'Einstand':>9} {'Gewinn':>9}  Status")
    lines.append(f"  {'-'*12} {'-'*14} {'-'*12} {'-'*13} {'-'*9} {'-'*9} {'-'*9}  {'-'*16}")
    t_btc = Decimal("0"); t_erl = Decimal("0"); t_ak = Decimal("0"); t_gain = Decimal("0")
    for sr in sorted(fees, key=lambda r: r.sell_tx.date):
        tx = sr.sell_tx
        src = wallet_label(tx.wallet, None if show_wallet else (labels or {}))
        kurs = f"{_r(sr.price_per_btc):,.2f}" if sr.is_priced else "—"
        erl = f"{_r(sr.proceeds_eur):,.2f}" if sr.is_priced else "—"
        ak = _cost_sum(sr)
        gain = f"{_signed(sr.total_gain)}" if sr.is_priced else "—"
        lines.append(
            f"  {de_date(tx.date)!s:<12} {src:<14} {sr.disposed_btc:>12.8f} {kurs:>13} "
            f"{erl:>9} {_r(ak):>9,.2f} {gain:>9}  {_fee_status(sr)}"
        )
        t_btc += sr.disposed_btc
        t_ak += ak
        if sr.is_priced:
            t_erl += _r(sr.proceeds_eur)
            t_gain += sr.total_gain
    lines.append(f"  {'─'*99}")
    lines.append(
        f"  {'SUMME':<27} {t_btc:>12.8f} {'':>13} {_r(t_erl):>9,.2f} {_r(t_ak):>9,.2f} {_signed(t_gain):>9}"
    )
    taxable = sum((sr.total_gain_taxable for sr in fees), Decimal("0"))
    free = sum((sr.total_gain_tax_free for sr in fees), Decimal("0"))
    lines.append(f"  davon steuerpflichtig (bis 1 Jahr): {_signed(taxable)} EUR   steuerfrei (über 1 Jahr): {_signed(free)} EUR")
    unpriced = [sr for sr in fees if not sr.is_priced]
    if unpriced:
        u_btc = sum((sr.disposed_btc for sr in unpriced), Decimal("0"))
        lines.append(f"  ACHTUNG: {len(unpriced)} Gebühr(en) über {u_btc:.8f} BTC ohne Tageskurs — Bestandsabgang")
        lines.append(f"  gebucht, Veräußerungserlös und Gewinn dafür NICHT ermittelt (siehe Warnungen).")
    return lines


def _gift_table(gifts: list[SellResult], show_wallet: bool, labels: dict | None = None) -> list[str]:
    """Tabelle der unentgeltlichen Übertragungen, eine Zeile je Anschaffungs-Lot:
    Für den Empfänger laufen Anschaffungszeitpunkt und -kosten weiter
    (§ 23 Abs. 1 Satz 3 EStG), deshalb sind sie hier ausgewiesen."""
    lines = []
    lines.append(f"  {'Datum':<12} {'Quelle':<14} {'Menge BTC':>12} {'Anschaffung':<12} {'Einstand/BTC':>13} {'Einstand':>10} {'Wert*':>10}")
    lines.append(f"  {'-'*12} {'-'*14} {'-'*12} {'-'*12} {'-'*13} {'-'*10} {'-'*10}")
    t_btc = Decimal("0"); t_ak = Decimal("0"); t_val = Decimal("0"); any_val = False
    for sr in sorted(gifts, key=lambda r: r.sell_tx.date):
        tx = sr.sell_tx
        src = wallet_label(tx.wallet, None if show_wallet else (labels or {}))
        price = btc_prices.price_for_date(de_date(tx.date))
        for m in sr.matches:
            ak = _r(m.cost_per_btc * m.btc_used)
            val = f"{_r(m.btc_used * price):,.2f}" if price is not None else "—"
            lines.append(
                f"  {de_date(tx.date)!s:<12} {src:<14} {m.btc_used:>12.8f} {de_date(m.lot_purchase_date)!s:<12} "
                f"{m.cost_per_btc:>13,.2f} {ak:>10,.2f} {val:>10}"
            )
            t_btc += m.btc_used; t_ak += ak
            if price is not None:
                t_val += _r(m.btc_used * price); any_val = True
        if sr.unmatched_btc > 0:
            lines.append(
                f"  {de_date(tx.date)!s:<12} {src:<14} {sr.unmatched_btc:>12.8f} {'unbekannt':<12} "
                f"{'—':>13} {'—':>10} {'—':>10}  NICHT ZUGEORDNET"
            )
            t_btc += sr.unmatched_btc
    lines.append(f"  {'─'*89}")
    lines.append(f"  {'SUMME':<27} {t_btc:>12.8f} {'':<12} {'':>13} {_r(t_ak):>10,.2f} {(f'{_r(t_val):,.2f}' if any_val else '—'):>10}")
    lines.append("  * Wert zum Tagesschlusskurs des Übertragungstags — nachrichtlich (z.B. für eine")
    lines.append("    Zuwendungsbestätigung), ohne Bedeutung für § 23 EStG.")
    return lines


class TaxReport:
    def __init__(
        self,
        all_transactions: list[Transaction],
        sell_results: list[SellResult],
        remaining_lots: list[Lot],
        warnings: list,
        year: int | None = None,
        internal_warnings: list | None = None,
        fee_results: list[SellResult] | None = None,
        gift_results: list[SellResult] | None = None,
        wallet_labels: dict[str, str] | None = None,
        moves: list | None = None,
    ):
        self.all_transactions = all_transactions
        # Neutrale Wallet-Bezeichnungen für die offiziellen Dokumente (SA-016)
        # und die Umbuchungen des Jahres (BMF Rn. 103, nur KYC hier sichtbar)
        self.labels = wallet_labels or {}
        self.moves = [r for r in (moves or []) if not r.no_kyc]
        self.sell_results = sell_results
        self.remaining_lots = remaining_lots
        self.warnings = warnings                       # nur Finanzamt-taugliche
        self.internal_warnings = internal_warnings or []  # noKYC — nur intern
        self.year = year

        # Gebühren-Abgänge (Veräußerung des Gebührenanteils) und unentgeltliche
        # Übertragungen — wie Verkäufe nach Jahr und KYC/noKYC getrennt (H8)
        def _in_year(sr):
            return not year or de_date(sr.sell_tx.date).year == year
        all_fees = [sr for sr in (fee_results or []) if _in_year(sr)]
        all_gifts = [sr for sr in (gift_results or []) if _in_year(sr)]
        self.fees = [sr for sr in all_fees if not sr.sell_tx.no_kyc]
        self.no_kyc_fees = [sr for sr in all_fees if sr.sell_tx.no_kyc]
        self.gifts = [sr for sr in all_gifts if not sr.sell_tx.no_kyc]
        self.no_kyc_gifts = [sr for sr in all_gifts if sr.sell_tx.no_kyc]

        # Filterung auf gewünschtes Jahr (deutsches Kalenderjahr!) — noKYC immer separat halten
        if year:
            all_buys = [t for t in all_transactions if t.type == TxType.BUY and de_date(t.date).year == year]
            all_sells = [sr for sr in sell_results if de_date(sr.sell_tx.date).year == year]
        else:
            all_buys = [t for t in all_transactions if t.type == TxType.BUY]
            all_sells = sell_results

        self.buys = [t for t in all_buys if not t.no_kyc]
        self.no_kyc_buys = [t for t in all_buys if t.no_kyc]

        # Verkäufe trennen: KYC → offizieller Report, noKYC → nur intern
        self.sells = [sr for sr in all_sells if not sr.sell_tx.no_kyc]
        self.no_kyc_sells = [sr for sr in all_sells if sr.sell_tx.no_kyc]

        # Verbleibende Lots ebenfalls aufteilen. Der Aufrufer liefert bei einem
        # Jahresreport den Bestand zum 31.12. dieses Jahres (SA2-14) — vorher hing
        # die Anzeige an date.today(): derselbe Report für 2024, zweimal erzeugt,
        # sah 2024 anders aus als 2026. Ein Steuerdokument muss aus den Daten
        # allein reproduzierbar sein, nicht aus dem Erstellungszeitpunkt.
        self._all_remaining_lots = remaining_lots
        self.remaining_lots = [l for l in remaining_lots if not l.no_kyc]
        self.no_kyc_lots = [l for l in remaining_lots if l.no_kyc]

        # noKYC-Wallet-Bewegungen (TRANSFER_IN/OUT und Schenkungen aus bitbox/nokyc/, wallets/nokyc/)
        transfer_types = (TxType.TRANSFER_IN, TxType.TRANSFER_OUT, TxType.GIFT_OUT)
        if year:
            all_transfers = [t for t in all_transactions if t.type in transfer_types and de_date(t.date).year == year]
        else:
            all_transfers = [t for t in all_transactions if t.type in transfer_types]
        self.no_kyc_transfers = [t for t in all_transfers if t.no_kyc]

    def print_report(self) -> str:
        lines = []
        year_label = str(self.year) if self.year else "Gesamt (alle Jahre)"

        lines.append("=" * 72)
        lines.append(f"  Bitcoin Steuerreport Deutschland — {year_label}")
        lines.append(f"  Methode: FiFo, walletbezogen  |  Veräußerungsfrist: ein Jahr  |  § 23 EStG")
        lines.append("=" * 72)

        if self.warnings:
            lines.append("")
            lines.append("!! WARNUNGEN !!")
            for w in self.warnings:
                lines.append(f"  {w}")

        # --- Käufe ---
        lines.append("")
        lines.append("KÄUFE")
        lines.append("-" * 72)
        lines.append(f"  {'Datum':<12} {'Quelle':<14} {'BTC-Menge':>14} {'Kurs EUR/BTC':>16} {'Gebühr':>12} {'Einstand':>14}")
        lines.append(f"  {'-'*12} {'-'*14} {'-'*14} {'-'*16} {'-'*12} {'-'*14}")

        total_buy_btc: Decimal = Decimal("0")
        total_buy_eur: Decimal = Decimal("0")
        total_buy_fee: Decimal = Decimal("0")

        for tx in sorted(self.buys, key=lambda t: t.date):
            einstand = _r(tx.eur_amount + tx.fee_eur)
            lines.append(
                f"  {de_date(tx.date)!s:<12} {tx.source:<14} {tx.btc_amount:>14.8f} "
                f"{_r(tx.eur_price_per_btc):>16,.2f} {_r(tx.fee_eur):>12,.2f} {einstand:>14,.2f}"
            )
            total_buy_btc += tx.btc_amount
            total_buy_eur += tx.eur_amount
            total_buy_fee += tx.fee_eur

        lines.append(f"  {'─'*72}")
        lines.append(f"  {'SUMME':<28} {total_buy_btc:>14.8f} {'':>16} {_r(total_buy_fee):>12,.2f} {_r(total_buy_eur + total_buy_fee):>14,.2f}")

        # --- Verkäufe ---
        taxable_sells = [sr for sr in self.sells if any(not m.is_tax_free for m in sr.matches)]
        tax_free_sells = [sr for sr in self.sells if any(m.is_tax_free for m in sr.matches)]
        # Deckungstest, kein Leere-Test: Verkäufe ohne JEDE Lot-Zuordnung fallen
        # durch BEIDE any()-Filter und würden spurlos verschwinden; nur TEILWEISE
        # gedeckte Verkäufe stehen zwar oben, aber die ungedeckte Menge bliebe
        # sonst unerwähnt und würde als steuerfrei mitgezählt.
        uncovered_sells = [sr for sr in self.sells if not sr.is_fully_covered]

        if uncovered_sells:
            lines.append("")
            lines.append("VERÄUSSERUNGEN OHNE VOLLSTÄNDIGE ANSCHAFFUNGS-ZUORDNUNG")
            lines.append("-" * 72)
            for sr in uncovered_sells:
                tx = sr.sell_tx
                lines.append(
                    f"  Verkauf: {de_date(tx.date)}  {tx.source}  "
                    f"{tx.btc_amount:.8f} BTC  =  {_r(tx.eur_amount):,.2f} EUR"
                )
                if sr.matches:
                    lines.append(
                        f"    ACHTUNG: nur {sr.total_btc_matched:.8f} BTC konnten zugeordnet werden."
                    )
                    lines.append(
                        f"    Für {sr.unmatched_btc:.8f} BTC sind Haltedauer und Steuerfreiheit "
                        "NICHT nachgewiesen."
                    )
                else:
                    lines.append(
                        "    ACHTUNG: kein Anschaffungsgeschäft zugeordnet — Haltedauer und "
                        "Steuerfreiheit NICHT nachgewiesen."
                    )
            lines.append("")

        if taxable_sells:
            lines.append("")
            lines.append("STEUERPFLICHTIGE VERÄUSSERUNGEN (Veräußerung innerhalb eines Jahres)")
            lines.append("-" * 72)
            for sr in taxable_sells:
                lines.extend(_format_sell(sr, only_taxable=True, labels=self.labels))

        if tax_free_sells:
            lines.append("")
            lines.append("STEUERFREIE VERÄUSSERUNGEN (Veräußerung nach mehr als einem Jahr)")
            lines.append("-" * 72)
            for sr in tax_free_sells:
                lines.extend(_format_sell(sr, only_taxable=False, labels=self.labels))

        # --- Gebühren in BTC (Veräußerung des Gebührenanteils) ---
        if self.fees:
            lines.append("")
            lines.append("GEBÜHREN IN BITCOIN — Veräußerung des Gebührenanteils")
            lines.append("-" * 72)
            lines.append("  Netzwerk- und Auszahlungsgebühren, die in Bitcoin entrichtet wurden, sind ein")
            lines.append("  Tausch gegen eine Dienstleistung und damit eine Veräußerung des Gebührenanteils")
            lines.append("  (BMF-Schreiben v. 06.03.2025, Rn. 54, 60). Der übertragene Bestand selbst bleibt")
            lines.append("  bei Überträgen zwischen eigenen Wallets steuerneutral. Bewertung: Tagesschluss-")
            lines.append("  kurs BTC/EUR (Bitstamp) des Kalendertags (Rn. 43, 91).")
            lines.append("")
            lines.extend(_fee_table(self.fees, show_wallet=False, labels=self.labels))

        # --- Unentgeltliche Übertragungen ---
        if self.gifts:
            lines.append("")
            lines.append("UNENTGELTLICHE ÜBERTRAGUNGEN (Schenkung/Spende) — kein Veräußerungsgeschäft")
            lines.append("-" * 72)
            lines.append("  Keine Veräußerung i.S.d. § 23 EStG, da keine entgeltliche Übertragung; der")
            lines.append("  Bestand vermindert sich um die übertragene Menge. Für den Empfänger gelten")
            lines.append("  Anschaffungszeitpunkt und -kosten des Übertragenden fort (§ 23 Abs. 1 Satz 3")
            lines.append("  EStG). Einstufung: Wallet-Notiz enthält ein Schenkungs-/Spendenwort.")
            lines.append("")
            lines.extend(_gift_table(self.gifts, show_wallet=False, labels=self.labels))

        # --- Umbuchungen zwischen eigenen Wallets (walletbezogenes FiFo) ---
        if self.moves:
            lines.append("")
            lines.append("UMBUCHUNGEN ZWISCHEN EIGENEN WALLETS — keine Veräußerung")
            lines.append("-" * 72)
            lines.append("  FiFo je Wallet (BMF-Schreiben v. 06.03.2025, Rn. 62): bei einem Übertrag gibt")
            lines.append("  die abgebende Wallet ihre zuerst angeschafften Einheiten ab; Anschaffungsdatum")
            lines.append("  und -kosten gehen mit in die empfangende Wallet.")
            lines.append("")
            lines.extend(move_table(self.moves, self.labels))

        # --- Jahres-Zusammenfassung ---
        lines.extend(self._summary_section())

        # --- Verbleibende Bestände (Stichtag: 31.12. des Berichtsjahres) ---
        lines.extend(self._remaining_lots_section())

        return "\n".join(lines)

    def nokyc_report(self, official: bool = True) -> str | None:
        """Gibt den noKYC-Intern-Report zurück, oder None wenn keine noKYC-Daten vorhanden.

        `official=False`: Jahr allein mit noKYC-Vorgängen — es gibt dann keinen
        Steuerreport und keinen Nachweis (report_years(official=True)), der Kopf
        verweist nicht auf Dateien, die nicht entstehen."""
        if (not self.no_kyc_buys and not self.no_kyc_lots
                and not self.no_kyc_transfers and not self.no_kyc_sells
                and not self.no_kyc_fees and not self.no_kyc_gifts
                and not self.internal_warnings):
            return None
        year_label = str(self.year) if self.year else "Gesamt"
        lines = []
        lines.append("=" * 72)
        lines.append("  !! INTERN — NICHT UNGEFRAGT WEITERGEBEN !!")
        lines.append("")
        lines.append("  Diese Datei enthält noKYC-Käufe und -Verkäufe (Bisq / Robosats / P2P)")
        lines.append("  für die eigene Buchführung. Sie gehört nicht in die Belegkette des")
        combined = self._combined_tax_section()
        lines.append("  Steuernachweises. Steuerpflichtige Gewinne daraus gehören aber in die")
        lines.append("  Steuererklärung" + (" (Abschnitt STEUERERKLÄRUNG)." if combined else "."))
        lines.append("")
        if official:
            lines.append(f"  Steuernachweis:     steuernachweis_{year_label}.txt")
            lines.append(f"  Steuerreport:       steuerreport_{year_label}.txt")
        else:
            lines.append(f"  Für {year_label} gibt es keinen Steuernachweis und keinen Steuerreport:")
            lines.append("  im Jahr gibt es dafür keine KYC-Vorgänge.")
        lines.append("=" * 72)
        lines.extend(combined)
        # Warnungen, die noKYC-Vorgänge betreffen: stehen bewusst NUR hier,
        # nicht im Steuerreport und nicht im Nachweis.
        if self.internal_warnings:
            lines.append("")
            lines.append("!! HINWEISE ZU noKYC-VORGÄNGEN !!")
            for w in self.internal_warnings:
                # .full: dieser Report ist ausdrücklich NICHT für das Finanzamt,
                # hier ist der Dateiname die eigentlich nützliche Angabe
                lines.append(f"  {getattr(w, 'full', w)}")
            lines.append("")
        lines.extend(self._no_kyc_section())
        return "\n".join(lines)

    def _combined_tax_section(self) -> list[str]:
        """Freigrenze über KYC und noKYC zusammen (§ 23 Abs. 3 Satz 5 EStG).

        Steuerreport und Nachweis rechnen nur mit KYC-Vorgängen. Ein Hinweis dort,
        sobald noKYC-Gewinne existieren, verriete sie (Ein-Weg-Indikator, vgl.
        main._generate_report). Die gemeinsame Rechnung steht deshalb nur hier.
        """
        if not self.year or not (self.no_kyc_sells or self.no_kyc_fees):
            return []
        fg = _freigrenze(self.year)

        def taxable(results) -> Decimal:
            return sum((sr.total_gain_taxable for sr in results), Decimal("0"))

        kyc = taxable(self.sells) + taxable(self.fees)
        nk_sells = taxable(self.no_kyc_sells)
        nk_fees = taxable(self.no_kyc_fees)
        total = kyc + nk_sells + nk_fees
        lines = [
            "",
            f"STEUERERKLÄRUNG {self.year} — FREIGRENZE KYC UND noKYC ZUSAMMEN",
            "-" * 72,
            "  Die Freigrenze gilt je Person für alle privaten Veräußerungsgeschäfte",
            "  des Jahres zusammen (§ 23 Abs. 3 Satz 5 EStG). Steuerreport und",
            "  Steuernachweis rechnen nur mit den KYC-Vorgängen; maßgeblich ist die",
            "  Summe unten.",
            "",
            f"  Gewinn steuerpflichtig, KYC:                  {_r(kyc):>12,.2f} EUR",
            f"  Gewinn steuerpflichtig, noKYC:                {_r(nk_sells + nk_fees):>12,.2f} EUR",
            f"    davon aus Verkäufen:                        {_r(nk_sells):>12,.2f} EUR",
            f"    davon aus Gebühren in BTC:                  {_r(nk_fees):>12,.2f} EUR",
            f"  {'─' * 65}",
            f"  Gewinn steuerpflichtig gesamt (Bitcoin):      {_r(total):>12,.2f} EUR",
        ]
        grenze = f"Freigrenze {self.year} ({_r(fg):,.0f} EUR)"
        if total >= fg:
            # wie im Steuerreport: exakt die Grenze ist bereits voll steuerpflichtig
            lines.append(f"  {grenze}: ERREICHT/ÜBERSCHRITTEN → voller Betrag steuerpflichtig")
            lines.append("  Anlage SO: JA, mit dem gesamten Gewinn, auch dem noKYC-Anteil.")
            lines.append("  Mehrere Veräußerungen: gesonderte Aufstellung beilegen; der")
            lines.append("  Steuernachweis enthält nur den KYC-Teil.")
        elif total > 0:
            lines.append(f"  {grenze}: NICHT ERREICHT → steuerfrei")
            lines.append("  Anlage SO: kein Gewinn einzutragen." if self.year >= LONG_TERM_PROCEEDS_SINCE
                         else "  Anlage SO: keine Angabe nötig.")
        elif total < 0:
            lines.append("  Ergebnis ist ein Verlust: in der Anlage SO angeben, einschließlich des")
            lines.append("  noKYC-Anteils. Er wird mit Gewinnen aus privaten Veräußerungsgeschäften")
            lines.append("  des Vorjahres oder späterer Jahre verrechnet (§ 23 Abs. 3 Satz 8 EStG).")
        else:
            lines.append(f"  {grenze}: kein steuerpflichtiger Gewinn")
        lines.extend(long_term_proceeds_lines(
            self.year, self.sells + self.fees + self.no_kyc_sells + self.no_kyc_fees,
            lambda v: f"{v:,.2f} EUR", scope=" (KYC und noKYC)"))
        lines.append("  Weitere private Veräußerungsgeschäfte (z. B. Gold, andere Kryptowerte)")
        lines.append("  zählen für die Freigrenze mit.")
        unpriced = [sr for sr in self.fees + self.no_kyc_fees if not sr.is_priced]
        uncovered = sum((sr.unmatched_btc for sr in
                         self.sells + self.fees + self.no_kyc_sells + self.no_kyc_fees), Decimal("0"))
        if unpriced or uncovered > 0:
            lines.append("  ACHTUNG: Summen unvollständig (Gebühren ohne Tageskurs oder Mengen")
            lines.append("  ohne Anschaffung, Einzelheiten in den Abschnitten unten bzw. im Report).")
        return lines

    def _summary_section(self) -> list[str]:
        lines = []
        year_label = str(self.year) if self.year else "Gesamt"
        freigrenze = _freigrenze(self.year) if self.year else None

        total_proceeds = sum((_r(sr.sell_tx.eur_amount) for sr in self.sells), Decimal("0"))
        total_fees_sell = sum((_r(sr.sell_tx.fee_eur) for sr in self.sells), Decimal("0"))
        # Gebühren-Abgänge sind Veräußerungen: ihre Gewinne zählen mit — für die
        # Freigrenze und für die Jahressumme (H8). Getrennt ausgewiesen, damit
        # man sieht, wie viel davon aus Verkäufen und wie viel aus Gebühren stammt.
        fee_gain_taxable = sum((sr.total_gain_taxable for sr in self.fees), Decimal("0"))
        fee_gain_tax_free = sum((sr.total_gain_tax_free for sr in self.fees), Decimal("0"))
        fee_proceeds = sum((_r(sr.proceeds_eur) for sr in self.fees if sr.is_priced), Decimal("0"))
        total_gain_taxable = sum((sr.total_gain_taxable for sr in self.sells), Decimal("0")) + fee_gain_taxable
        total_gain_tax_free = sum((sr.total_gain_tax_free for sr in self.sells), Decimal("0")) + fee_gain_tax_free

        lines.append("")
        lines.append(f"ZUSAMMENFASSUNG {year_label}")
        lines.append("=" * 72)
        lines.append(f"  Veräußerungserlöse (gesamt):      {_r(total_proceeds):>14,.2f} EUR")
        lines.append(f"  Verkaufsgebühren:                 {_r(total_fees_sell):>14,.2f} EUR")
        if self.fees:
            lines.append(f"  Gebühren in BTC (Wert, veräußert): {_r(fee_proceeds):>13,.2f} EUR  ({len(self.fees)} Vorgänge)")

        if freigrenze is not None:
            if total_gain_taxable > 0:
                # § 23 Abs. 3 EStG: steuerfrei nur, wenn der Gesamtgewinn WENIGER als
                # die Freigrenze beträgt — exakt 1.000,00 EUR ist bereits voll steuerpflichtig
                if total_gain_taxable >= freigrenze:
                    status = f"ERREICHT/ÜBERSCHRITTEN (Grenze: {_r(freigrenze):,.2f} EUR) → voller Betrag steuerpflichtig"
                else:
                    status = f"NICHT ERREICHT (steuerfrei bleibt nur ein Gesamtgewinn unter {_r(freigrenze):,.2f} EUR) → steuerfrei"
            else:
                status = "kein steuerpflichtiger Gewinn"

            lines.append(f"  ─────────────────────────────────────────────────────────────────")
            lines.append(f"  Gewinn steuerpflichtig (bis 1 Jahr): {_r(total_gain_taxable):>10,.2f} EUR")
            if self.fees:
                lines.append(f"    davon aus Gebühren in BTC:         {_r(fee_gain_taxable):>10,.2f} EUR")
            lines.append(f"  Gewinn steuerfrei (über 1 Jahr):     {_r(total_gain_tax_free):>10,.2f} EUR")
            if self.fees:
                lines.append(f"    davon aus Gebühren in BTC:         {_r(fee_gain_tax_free):>10,.2f} EUR")
            lines.append(f"  Freigrenze {self.year} ({_r(freigrenze):,.0f} EUR): {status}")
            if total_gain_taxable < 0:
                lines.append("  Ergebnis ist ein Verlust: in der Anlage SO angeben. Er wird mit Gewinnen aus")
                lines.append("  privaten Veräußerungsgeschäften des Vorjahres oder späterer Jahre")
                lines.append("  verrechnet (§ 23 Abs. 3 Satz 8 EStG).")
            lines.append(f"  Hinweis: Die Freigrenze gilt für ALLE privaten Veräußerungsgeschäfte")
            lines.append(f"  des Jahres zusammen (§ 23 EStG) — nicht nur für Bitcoin.")
        else:
            lines.append(f"  ─────────────────────────────────────────────────────────────────")
            lines.append(f"  Gewinn steuerpflichtig (bis 1 Jahr): {_r(total_gain_taxable):>10,.2f} EUR")
            if self.fees:
                lines.append(f"    davon aus Gebühren in BTC:         {_r(fee_gain_taxable):>10,.2f} EUR")
            lines.append(f"  Gewinn steuerfrei (über 1 Jahr):     {_r(total_gain_tax_free):>10,.2f} EUR")
            if self.fees:
                lines.append(f"    davon aus Gebühren in BTC:         {_r(fee_gain_tax_free):>10,.2f} EUR")

        lines.append(f"  Gesamtgewinn/-verlust:            {_r(total_gain_taxable + total_gain_tax_free):>14,.2f} EUR")
        lines.extend(long_term_proceeds_lines(self.year, self.sells + self.fees, lambda v: f"{v:,.2f} EUR"))

        unpriced = [sr for sr in self.fees if not sr.is_priced]
        if unpriced:
            u_btc = sum((sr.disposed_btc for sr in unpriced), Decimal("0"))
            lines.append(f"  {'─'*65}")
            lines.append(f"  ACHTUNG: {len(unpriced)} Gebühr(en) über {u_btc:.8f} BTC ohne Tageskurs.")
            lines.append(f"  Deren Veräußerungsgewinn ist in den Summen NICHT enthalten.")

        # Ohne diesen Hinweis liest sich die Summe als vollständig — sie enthält
        # aber nur die Mengen, für die überhaupt ein Einstandspreis existiert.
        uncovered_btc = sum((sr.unmatched_btc for sr in self.sells + self.fees), Decimal("0"))
        if uncovered_btc > 0:
            lines.append(f"  {'─'*65}")
            lines.append(f"  ACHTUNG: {uncovered_btc:.8f} BTC ohne Anschaffungs-Zuordnung.")
            lines.append(f"  Für diese Menge sind Haltedauer und Steuerfreiheit NICHT")
            lines.append(f"  nachgewiesen; sie sind in den Gewinnsummen NICHT enthalten.")

        lines.append("=" * 72)
        return lines

    def _remaining_lots_section(self) -> list[str]:
        if not self.remaining_lots:
            return []
        lines = []
        lines.append("")
        stichtag = f" — Stand 31.12.{self.year}" if self.year else ""
        lines.append(f"VERBLEIBENDE BTC-BESTÄNDE (noch nicht veräußert){stichtag}")
        lines.append("-" * 72)
        lines.append(f"  {'Kaufdatum':<12} {'Quelle':<14} {'BTC-Bestand':>14} {'Einstand EUR/BTC':>18} {'Wert EUR':>12}")
        lines.append(f"  {'-'*12} {'-'*14} {'-'*14} {'-'*18} {'-'*12}")
        total_btc = Decimal("0")
        # Je Wallet ein Block: walletbezogen ist der Bestand je Wallet die
        # Grundlage der nächsten FiFo-Zuordnung (Rn. 62)
        for wallet, lots in lots_by_wallet(self.remaining_lots):
            sub = sum((l.btc_amount for l in lots), Decimal("0"))
            lines.append(f"  {wallet_label(wallet, self.labels)}:  {sub:.8f} BTC")
            for lot in lots:
                wert = _r(lot.btc_amount * lot.cost_per_btc)
                lines.append(
                    f"  {de_date(lot.purchase_date)!s:<12} {lot.source:<14} {lot.btc_amount:>14.8f} "
                    f"{lot.cost_per_btc:>18,.2f} {wert:>12,.2f}"
                )
            total_btc += sub
        lines.append(f"  {'─'*72}")
        lines.append(f"  {'GESAMT':<28} {total_btc:>14.8f}")
        return lines

    def _no_kyc_section(self) -> list[str]:
        lines = []
        lines.append("")
        lines.append("~" * 72)
        lines.append("  INTERNE ÜBERSICHT — noKYC (Bisq/Robosats/P2P)")
        lines.append("  Nicht ungefragt weitergeben — eigene Kalkulation und Rückfragen")
        lines.append("~" * 72)

        if self.no_kyc_buys:
            lines.append("")
            lines.append(f"  {'Datum':<12} {'Quelle':<10} {'BTC-Menge':>14} {'Kurs EUR/BTC':>16} {'Gebühr':>12} {'Einstand':>14}")
            lines.append(f"  {'-'*12} {'-'*10} {'-'*14} {'-'*16} {'-'*12} {'-'*14}")

            total_btc = Decimal("0")
            total_eur = Decimal("0")
            total_fee = Decimal("0")

            for tx in sorted(self.no_kyc_buys, key=lambda t: t.date):
                einstand = _r(tx.eur_amount + tx.fee_eur)
                lines.append(
                    f"  {de_date(tx.date)!s:<12} {tx.source:<10} {tx.btc_amount:>14.8f} "
                    f"{_r(tx.eur_price_per_btc):>16,.2f} {_r(tx.fee_eur):>12,.2f} {einstand:>14,.2f}"
                )
                total_btc += tx.btc_amount
                total_eur += tx.eur_amount
                total_fee += tx.fee_eur

            lines.append(f"  {'─'*72}")
            lines.append(f"  {'SUMME':<24} {total_btc:>14.8f} {'':>16} {_r(total_fee):>12,.2f} {_r(total_eur + total_fee):>14,.2f}")

        if self.no_kyc_sells:
            lines.append("")
            lines.append("  noKYC-VERKÄUFE (aus noKYC-FiFo-Pool)")
            lines.append("  Hinweis: Haltefrist/Gewinn zur eigenen steuerlichen Einordnung.")
            for sr in self.no_kyc_sells:
                tx = sr.sell_tx
                lines.append("")
                lines.append(
                    f"  Verkauf: {de_date(tx.date)}  {tx.btc_amount:.8f} BTC  "
                    f"@  {_r(tx.eur_price_per_btc):,.2f} EUR/BTC  =  {_r(tx.eur_amount):,.2f} EUR  ({_note(tx.note)})"
                )
                for m in sr.matches:
                    status = "haltefrist abgelaufen" if m.is_tax_free else f"{m.holding_days} Tage — innerhalb Haltefrist"
                    lines.append(
                        f"    Lot: Kauf {de_date(m.lot_purchase_date)}  ({_lot_origin(m, None, tx.source)})  "
                        f"{m.btc_used:.8f} BTC  @  {m.cost_per_btc:,.2f} EUR/BTC"
                        f"  →  {_signed(m.gain_eur)} EUR  [{status}]"
                    )
                lines.append(f"    Gewinn gesamt: {_signed(sr.total_gain)} EUR")
            nk_tax = sum((sr.total_gain_taxable for sr in self.no_kyc_sells), Decimal("0"))
            nk_free = sum((sr.total_gain_tax_free for sr in self.no_kyc_sells), Decimal("0"))
            lines.append("")
            lines.append(f"  SUMME noKYC-Verkäufe — davon steuerpflichtig (bis 1 Jahr): {_signed(nk_tax)} EUR"
                         f"   steuerfrei (über 1 Jahr): {_signed(nk_free)} EUR")

        if self.no_kyc_fees:
            lines.append("")
            lines.append("  noKYC-GEBÜHREN IN BTC (Veräußerung des Gebührenanteils, aus noKYC-Pool)")
            lines.extend(_fee_table(self.no_kyc_fees, show_wallet=True))

        if self.no_kyc_gifts:
            lines.append("")
            lines.append("  noKYC-UNENTGELTLICHE ÜBERTRAGUNGEN (Schenkung/Spende, aus noKYC-Pool)")
            lines.extend(_gift_table(self.no_kyc_gifts, show_wallet=True))

        if self.no_kyc_lots:
            stichtag_nokyc = f" — Stand 31.12.{self.year}" if self.year else ""
            lines.append("")
            lines.append(f"  VERBLEIBENDE noKYC-BESTÄNDE{stichtag_nokyc}")
            lines.append(f"  {'Kaufdatum':<12} {'Quelle':<10} {'BTC-Bestand':>14} {'Einstand EUR/BTC':>18}")
            lines.append(f"  {'-'*12} {'-'*10} {'-'*14} {'-'*18}")
            total_btc = Decimal("0")
            for lot in sorted(self.no_kyc_lots, key=lambda l: l.purchase_date):
                lines.append(
                    f"  {de_date(lot.purchase_date)!s:<12} {lot.source:<10} {lot.btc_amount:>14.8f} "
                    f"{lot.cost_per_btc:>18,.2f}"
                )
                total_btc += lot.btc_amount
            lines.append(f"  {'─'*72}")
            lines.append(f"  {'GESAMT':<24} {total_btc:>14.8f}")

        if self.no_kyc_transfers:
            lines.append("")
            folders = ["bitbox/nokyc/"] + (["wallets/nokyc/"] if any(
                (own_wallet(t.source) or ("bitbox",))[0] != "bitbox" for t in self.no_kyc_transfers) else [])
            lines.append(f"  noKYC-WALLET-AKTIVITÄT ({', '.join(folders)})")
            lines.append(f"  {'Datum':<12} {'Wallet':<20} {'Typ':<12} {'BTC-Betrag':>14} {'Gebühr BTC':>12}  {'Note'}")
            lines.append(f"  {'-'*12} {'-'*20} {'-'*12} {'-'*14} {'-'*12}  {'-'*20}")
            total_in = Decimal("0")
            total_out = Decimal("0")
            total_fee = Decimal("0")
            _TYP = {TxType.TRANSFER_IN: "empfangen", TxType.TRANSFER_OUT: "gesendet", TxType.GIFT_OUT: "geschenkt"}
            for tx in sorted(self.no_kyc_transfers, key=lambda t: t.date):
                typ = _TYP.get(tx.type, tx.type.value)
                wallet = wallet_label(tx.source, None)
                fee = f"{tx.fee_btc:.8f}" if tx.fee_btc else ""
                lines.append(
                    f"  {de_date(tx.date)!s:<12} {wallet:<20} {typ:<12} {tx.btc_amount:>14.8f} {fee:>12}  {_note(tx.note)}"
                )
                if tx.type == TxType.TRANSFER_IN:
                    total_in += tx.btc_amount
                else:
                    total_out += tx.btc_amount
                total_fee += tx.fee_btc
            # Gebühren gehören zum Abgang: ohne sie stimmt der Saldo nie mit dem
            # echten Wallet-Stand überein (H8, Amount ist OHNE Fee).
            lines.append(f"  {'─'*72}")
            lines.append(f"  Gesamt empfangen: {total_in:>14.8f} BTC")
            lines.append(f"  Gesamt gesendet:  {total_out:>14.8f} BTC (zzgl. Gebühren {total_fee:.8f} BTC)")
            lines.append(f"  Netto (Saldo):    {total_in - total_out - total_fee:>14.8f} BTC")

        lines.append("~" * 72)
        return lines

    def save_csv(self, output_dir: Path) -> list[Path]:
        """Speichert Käufe und Verkäufe als separate CSV-Dateien."""
        output_dir.mkdir(parents=True, exist_ok=True)
        year_label = str(self.year) if self.year else "gesamt"
        saved = []

        # Käufe CSV
        buys_path = output_dir / f"kaeufe_{year_label}.csv"
        with open(buys_path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Datum", "Quelle", "BTC-Menge", "Kurs_EUR_per_BTC", "Gebuehr_EUR", "Einstand_EUR"])
            for tx in sorted(self.buys, key=lambda t: t.date):
                w.writerow([
                    de_date(tx.date),
                    tx.source,
                    f"{tx.btc_amount:.8f}",
                    f"{_r(tx.eur_price_per_btc):.2f}",
                    f"{_r(tx.fee_eur):.2f}",
                    f"{_r(tx.eur_amount + tx.fee_eur):.2f}",
                ])
        saved.append(buys_path)

        # Verkäufe CSV (aufgeschlüsselt nach Lots)
        sells_path = output_dir / f"verkaeufe_{year_label}.csv"
        with open(sells_path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([
                "Verkauf_Datum", "Verkauf_Quelle", "Verkauf_BTC", "Verkauf_EUR",
                "Kauf_Datum", "Kauf_Quelle", "BTC_Menge", "Einstand_EUR_per_BTC",
                "Verkaufspreis_EUR_per_BTC", "Gewinn_EUR", "Haltedauer_Tage", "Steuerfrei",
                # Pro Verkauf konstant (wie Verkauf_BTC/Verkauf_EUR): die Menge
                # dieses Verkaufs, der kein Anschaffungsgeschäft zugeordnet werden
                # konnte. Ohne die Spalte steht in einer Zeile Verkauf_BTC=2.0
                # neben BTC_Menge=0.5 und Steuerfrei=Ja — die Lücke wäre unsichtbar.
                "Nicht_zugeordnet_BTC",
                # Art des Bestandsabgangs (H8): Verkauf | Gebuehr | Schenkung.
                # Bei Gebuehr steht in Verkauf_BTC die Gebuehrenmenge, in
                # Verkauf_EUR ihr Wert zum Tageskurs; bei Schenkung ist der
                # Erloes 0 und Steuerfrei "entfaellt" (kein Veraeusserungsgeschaeft).
                "Art",
                # Wallet, aus der das Lot verbraucht wurde (walletbezogenes FiFo,
                # BMF Rn. 62) — am Ende angehängt, damit bestehende Auswertungen
                # ihre Spalten behalten
                "Wallet",
            ])
            _ART = {DisposalKind.SELL: "Verkauf", DisposalKind.FEE: "Gebuehr", DisposalKind.GIFT: "Schenkung"}
            all_disposals = sorted(self.sells + self.fees + self.gifts, key=lambda r: r.sell_tx.date)
            for sr in all_disposals:
                unmatched = f"{sr.unmatched_btc:.8f}"
                art = _ART[sr.kind]
                src = sr.sell_tx.source if sr.kind == DisposalKind.SELL else wallet_label(sr.sell_tx.wallet, self.labels)
                erloes = f"{_r(sr.proceeds_eur):.2f}" if sr.is_priced else ""
                for m in sr.matches:
                    if sr.kind == DisposalKind.GIFT:
                        preis, gewinn, frei = "", "", "entfaellt"
                    elif not sr.is_priced:
                        preis, gewinn, frei = "", "", "OHNE KURS"
                    else:
                        preis = f"{m.net_sell_price_per_btc:.2f}"
                        gewinn = f"{_r(m.gain_eur):.2f}"
                        frei = "Ja" if m.is_tax_free else "Nein"
                    w.writerow([
                        de_date(sr.sell_tx.date),
                        src,
                        f"{sr.disposed_btc:.8f}",
                        erloes,
                        de_date(m.lot_purchase_date),
                        m.lot_source,
                        f"{m.btc_used:.8f}",
                        f"{m.cost_per_btc:.2f}",
                        preis,
                        gewinn,
                        m.holding_days,
                        frei,
                        unmatched,
                        art,
                        wallet_label(m.lot_wallet, self.labels) if m.lot_wallet else "",
                    ])
                # Restzeile für die ungedeckte Menge. Ohne sie erscheint ein
                # komplett unzugeordneter Verkauf GAR NICHT in der Datei (die
                # Schleife über matches läuft leer) und BTC_Menge summiert sich
                # bei Teildeckung nicht auf Verkauf_BTC.
                if sr.unmatched_btc > 0:
                    w.writerow([
                        de_date(sr.sell_tx.date),
                        src,
                        f"{sr.disposed_btc:.8f}",
                        erloes,
                        "", "",
                        unmatched,
                        "", "", "", "",
                        "NICHT NACHGEWIESEN",
                        unmatched,
                        art,
                        "",
                    ])
        saved.append(sells_path)

        return saved


def _lot_origin(m, labels, sale_source: str) -> str:
    """Kaufquelle — plus die Wallet, aus der das Lot kam, wenn sie nicht die
    Plattform des Verkaufs ist (P2P-/Pocket-Verkauf aus der BitBox, Verkauf ohne
    Wallet-Angabe). Wie ein Lot in die verkaufende Wallet kam, zeigt der
    Abschnitt Umbuchungen."""
    if m.lot_wallet and m.lot_wallet != sale_source:
        return f"{m.lot_source}, aus {wallet_label(m.lot_wallet, labels)}"
    return m.lot_source


def _format_sell(sr: SellResult, only_taxable: bool, labels: dict | None = None) -> list[str]:
    lines = []
    tx = sr.sell_tx
    lines.append(
        f"  Verkauf: {de_date(tx.date)}  {tx.source}  "
        f"{tx.btc_amount:.8f} BTC  @  {_r(tx.eur_price_per_btc):,.2f} EUR/BTC  =  {_r(tx.eur_amount):,.2f} EUR"
    )
    if tx.fee_eur > 0:
        lines.append(f"           Gebühr: {_r(tx.fee_eur):,.2f} EUR")

    relevant_matches = [m for m in sr.matches if m.is_tax_free != only_taxable]
    for m in relevant_matches:
        status = "STEUERFREI" if m.is_tax_free else f"{m.holding_days} Tage"
        gain_str = f"{_signed(m.gain_eur)} EUR"
        lines.append(
            f"    Lot: Kauf {de_date(m.lot_purchase_date)}  ({_lot_origin(m, labels or {}, tx.source)})  "
            f"{m.btc_used:.8f} BTC  @  {m.cost_per_btc:,.2f} EUR/BTC"
            f"  →  {gain_str}  [{status}]"
        )

    sell_gain = sum(
        (m.gain_eur for m in sr.matches if m.is_tax_free != only_taxable),
        start=Decimal("0"),
    )
    lines.append(f"    Gewinn: {_signed(sell_gain)} EUR")
    lines.append("")
    return lines
