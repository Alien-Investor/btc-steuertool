"""Regressionen aus dem Release-Audit v1.7 (Runde 1) und die Summe für Zeile 49 der Anlage SO 2026.

Alle Fälle laufen über die CLI-Engine auf kleinen, erfundenen Datensätzen."""
import contextlib
import io
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import src.main as main
from src import fx_rates, parsers

H21 = ("id,exchange_name,depot_name,transaction_date,buy_asset,buy_amount,sell_asset,sell_amount,"
       "fee_asset,fee_amount,transaction_type,note,linked_transaction\n")
HBB = "Time,Type,Amount,Unit,Fee,Fee Unit,Address,Transaction ID,Note\n"
HSP = "Date (UTC),Label,Value (BTC),Balance (BTC),Fee (BTC),Txid\n"
HLE = ("Operation Date,Status,Currency Ticker,Operation Type,Operation Amount,Operation Fees,Operation Hash,"
       "Account Name,Account xpub,Countervalue Ticker,Countervalue at Operation Date,Countervalue at CSV Export\n")
HMS = "date,btc_amount,eur_amount,note,no_kyc,wallet\n"
HMB = "date,btc_amount,eur_amount,note,kyc,wallet\n"
HPO = ("type,date,value.currency,value.amount,cost.currency,cost.amount,fee.currency,fee.amount,price.amount\n")
HBI = ("Transaction ID; Transaction type; Currency; Asset; Eur (amount); Asset (amount); Asset (market price); "
       "Fee; Date (UTC - Coordinated Universal Time)\n")
HCT = ('"Type","Buy","Cur.","Sell","Cur.","Fee","Cur.","Exchange","Group","Comment","Date","Tx-ID"\n')


def reports(files: dict[str, str], *args: str, encoding: str = "utf-8") -> dict[str, str]:
    """Schreibt die CSVs, rechnet alle Jahre und liefert {Dateiname: Text}."""
    import sys
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode(encoding))
        argv, sys.argv = sys.argv, ["main.py", "--all", "--nachweis", "--data-dir", tmp, *args]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                main.main()
        finally:
            sys.argv = argv
        return {p.name: p.read_text(encoding="utf-8") for p in (Path(tmp) / "reports").iterdir()}


def section(text: str, title: str) -> str:
    """Tabellenzeilen nach einer Überschrift bis zur nächsten Trennlinie."""
    return text[text.index(title):] if title in text else ""


class MoveChainTest(unittest.TestCase):
    """b-1/b-2: Der Weg der abgegebenen Einheiten steht vollständig im Nachweis."""

    BUY = "1,21bitcoin,Depot,01.05.2022 10:00:00,BTC,0.02000000,EUR,700.00,EUR,0.00,trade,,\n"

    def test_manual_sale_on_the_day_of_the_transfer(self):
        # manual_sales kennt nur den Tag (12:00 UTC); die Umbuchung kam laut Uhrzeit danach an
        docs = reports({
            "Broker/21bitcoin-gesamt.csv": H21 + self.BUY
            + "2,21bitcoin,Depot,18.07.2024 15:00:00,,,BTC,0.01000000,BTC,0.00000000,withdrawal,,\n",
            "bitbox/cold.csv": HBB
            + "2024-07-18T15:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n"
            + "2024-07-18T18:05:00+02:00,sent,1000000,satoshi,,,bc1qy,aa02,\n",
            "manual_sales.csv": HMS + "2024-07-18,0.01000000,590.00,Privatverkauf,,cold\n",
        })
        text = section(docs["steuernachweis_2024.txt"], "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(text, r"2024-07-18 21bitcoin +BitBox-Wallet")

    def test_manual_sale_after_two_stations_on_one_day(self):
        docs = reports({
            "Broker/21bitcoin-gesamt.csv": H21 + self.BUY
            + "2,21bitcoin,Depot,18.07.2024 13:00:00,,,BTC,0.01000000,BTC,0.00000000,withdrawal,,\n",
            "bitbox/hot.csv": HBB
            + "2024-07-18T15:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n"
            + "2024-07-18T16:00:00+02:00,sent,800000,satoshi,0,satoshi,bc1qw,aa03,\n",
            "bitbox/cold.csv": HBB
            + "2024-07-18T16:05:00+02:00,received,800000,satoshi,,,bc1qw,aa03,\n"
            + "2024-07-18T18:05:00+02:00,sent,700000,satoshi,,,bc1qy,aa02,\n",
            "manual_sales.csv": HMS + "2024-07-18,0.00700000,410.00,Privatverkauf,,cold\n",
        })
        text = section(docs["steuernachweis_2024.txt"], "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(text, r"21bitcoin +BitBox-Wallet 2")
        self.assertRegex(text, r"BitBox-Wallet 2 +BitBox-Wallet 1")

    def test_delivery_of_a_manual_purchase_moved_on_the_same_day(self):
        docs = reports({
            "manual_buys.csv": HMB + "2024-03-05,0.01000000,580.00,Coinbase Kauf,ja,\n",
            "bitbox/hot.csv": HBB
            + "2024-03-05T09:30:00+01:00,received,1000000,satoshi,,,bc1qx,ab01,\n"
            + "2024-03-05T10:15:00+01:00,sent,990000,satoshi,10000,satoshi,bc1qy,ab02,\n",
            "bitbox/cold.csv": HBB
            + "2024-03-05T10:20:00+01:00,received,990000,satoshi,,,bc1qy,ab02,\n"
            + "2024-09-05T10:20:00+02:00,sent,400000,satoshi,,,bc1qz,ab03,Schenkung Neffe\n",
        })
        text = section(docs["steuernachweis_2024.txt"], "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(text, r"manuell erfasst +BitBox-Wallet 2")
        self.assertRegex(text, r"BitBox-Wallet 2 +BitBox-Wallet 1")


    def test_pocket_sale_stamped_before_the_withdrawal(self):
        docs = reports({
            "Broker/21bitcoin-gesamt.csv": H21 + self.BUY
            + "2,21bitcoin,Depot,18.07.2024 12:05:00,,,BTC,0.01200000,BTC,0.00000000,withdrawal,,\n",
            "bitbox/cold.csv": HBB
            + "2024-07-18T14:10:00+02:00,received,1200000,satoshi,,,bc1qx,aa01,\n"
            + "2024-07-18T14:20:00+02:00,sent,1000000,satoshi,,,bc1qy,aa02,\n",
            "Broker/Pocket_2024.csv": HPO
            + "deposit,2024-07-18T12:00:00.000Z,BTC,0.01000000,,,,,\n"
            + "exchange,2024-07-18T12:00:00.000Z,EUR,590.00,BTC,0.01000000,EUR,0,59000.00\n",
        })
        text = section(docs["steuernachweis_2024.txt"], "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(text, r"21bitcoin +BitBox-Wallet +0\.01000000")

    def test_only_the_sold_part_and_its_own_way(self):
        # a-2/b-2: 1 BTC gekauft, 0,5 direkt in die BitBox, 0,4 über Strike; 0,1 verkauft
        from src.models import Transaction, TxType
        from src.formal_report import generate_tax_free_proof
        from src import wallet_report
        from datetime import datetime, timezone

        def t(day, typ, btc, source, eur="0"):
            when = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
            return Transaction(when, typ, D(btc), D(eur), D("0"), D("0"), source, "", "")
        BUY, SELL, IN, OUT = TxType.BUY, TxType.SELL, TxType.TRANSFER_IN, TxType.TRANSFER_OUT
        txs = [t("2022-01-10T10:00", BUY, "1", "21bitcoin", "30000"),
               t("2022-02-01T10:00", OUT, "0.5", "21bitcoin"), t("2022-02-01T11:00", IN, "0.5", "bitbox:a"),
               t("2022-03-01T10:00", OUT, "0.4", "21bitcoin"), t("2022-03-01T11:00", IN, "0.4", "strike"),
               t("2022-03-05T10:00", OUT, "0.4", "strike"), t("2022-03-05T11:00", IN, "0.4", "bitbox:a"),
               t("2024-05-01T10:00", OUT, "0.1", "bitbox:a"), t("2024-05-01T11:00", IN, "0.1", "bison"),
               t("2024-05-02T10:00", SELL, "0.1", "bison", "6000")]
        engine = main.run_engine(txs, manual_links=[])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nachweis.txt"
            generate_tax_free_proof(txs, engine.sell_results, [], 2024, path, warnings=[], fee_results=[],
                                    gift_results=[], wallet_labels=wallet_report.official_labels(txs),
                                    moves=wallet_report.move_rows(engine))
            text = path.read_text(encoding="utf-8")
        self.assertNotIn("trike", text)
        table = section(text, "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(table, r"2022-02-01 21bitcoin +BitBox-Wallet +0\.10000000 2022-01-10")
        self.assertNotIn("0.50000000", table)

    def test_gift_only_year_shows_its_way(self):
        docs = reports({
            "Broker/21bitcoin-gesamt.csv": H21 + self.BUY
            + "2,21bitcoin,Depot,18.07.2023 12:05:00,,,BTC,0.01200000,BTC,0.00000000,withdrawal,,\n",
            "bitbox/hot.csv": HBB + "2023-07-18T14:10:00+02:00,received,1200000,satoshi,,,bc1qx,aa01,\n"
            + "2023-07-20T14:10:00+02:00,sent,1200000,satoshi,,,bc1qz,aa02,\n",
            "bitbox/cold.csv": HBB + "2023-07-20T14:20:00+02:00,received,1200000,satoshi,,,bc1qz,aa02,\n"
            + "2024-07-18T14:20:00+02:00,sent,1000000,satoshi,,,bc1qy,aa03,Schenkung Nichte\n",
        })
        text = docs["steuernachweis_2024.txt"]
        table = section(text, "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        self.assertRegex(table, r"21bitcoin +BitBox-Wallet 2 +0\.01000000")
        self.assertIn("BitBox Hardware Wallet CSV-Exporte (2 Wallets)", text)     # Zwischenstation zählt mit

    def test_many_moves_stay_fast(self):
        # c-2: 3.000 einzeln ausgezahlte Käufe, dann alles verkauft; vorher quadratisch
        import time
        from types import SimpleNamespace as NS
        from src.wallet_report import MoveRow, disposal_moves
        from datetime import datetime, timezone
        when = datetime(2024, 1, 1, tzinfo=timezone.utc)
        rows = [MoveRow(when, "a", "b", D("1"), [], "betrag", None, False, i) for i in range(1, 20001)]
        sale = NS(matches=[NS(lot_purchase_date=when, btc_used=D("1"), cost_per_btc=D("1"), lot_source="a",
                              lot_wallet="b", lot_path=((), i)) for i in range(1, 20001)])
        start = time.perf_counter()
        self.assertEqual(len(disposal_moves(rows, [sale])), 20000)
        self.assertLess(time.perf_counter() - start, 5)


class FxSourceTest(unittest.TestCase):
    """a-1: Die Kursquelle im Nachweis hängt nur an seinen eigenen Vorgängen."""

    KYC = {
        "Broker/Pocket_2023.csv": HPO
        + "deposit,2023-01-10T10:00:00.000Z,EUR,200.00,,,,,\n"
        + "exchange,2023-01-10T10:00:00.000Z,BTC,0.01000000,EUR,200.00,EUR,0,20000.00\n",
        "bitbox/haupt.csv": HBB
        + "2023-01-10T12:00:00+01:00,received,1000000,satoshi,,,bc1qa,tx1,\n"
        + "2024-06-01T09:00:00+02:00,sent,500000,satoshi,200,satoshi,bc1qb,tx2,Verkauf\n",
        "manual_sales.csv": HMS + "2024-06-01,0.00500000,300.00,Privatverkauf,,haupt\n",
    }
    NOKYC = {"Broker/cointracking_nokyc.csv": HCT
             + '"Trade","0.02","BTC","1000.00","USD","","","Kraken Zweitkonto","","","05.03.2024 12:00:00",""\n'}

    @staticmethod
    def _official(docs):
        return {n: t for n, t in docs.items() if n.startswith(("steuerreport", "steuernachweis"))}

    def test_nokyc_purchase_in_usd_leaves_no_trace(self):
        ohne = self._official(reports(self.KYC))
        mit = self._official(reports({**self.KYC, **self.NOKYC}))
        self.assertEqual(ohne, mit)
        self.assertNotIn("Fremdwährung", mit["steuernachweis_2024.txt"])

    def test_nokyc_purchase_with_manual_rate_leaves_no_trace(self):
        fx = {"fx_cache.json": '{"2024-03-05:USD": "0.92"}'}
        ohne = self._official(reports({**self.KYC, **fx}))
        mit = self._official(reports({**self.KYC, **fx, **self.NOKYC}))
        self.assertEqual(ohne, mit)

    def test_own_conversion_is_still_named(self):
        kyc = dict(self.KYC)
        kyc["Broker/Pocket_2023.csv"] = kyc["Broker/Pocket_2023.csv"].replace("EUR", "CHF")
        self.assertIn("Referenzkurse", reports(kyc)["steuernachweis_2024.txt"])
        fx = {"fx_cache.json": '{"2023-01-10:CHF": "1.01"}'}
        text = reports({**kyc, **fx})["steuernachweis_2024.txt"]
        self.assertIn("manuell erfasste Kurse", " ".join(text.split()))
        self.assertNotIn("Referenzkurse", text)


class LongTermProceedsTest(unittest.TestCase):
    """Anlage SO 2026, Zeile 49: Veräußerungspreise außerhalb der Jahresfrist (vor Gebühren)."""

    BUYS = ("B1; Buy; ; Btc; 250.00; 0.01000000; 25000.00; 0; 2023-05-01 10:00:00\n"
            "B2; Buy; ; Btc; 1800.00; 0.03000000; 60000.00; 0; 2026-03-01 10:00:00\n")

    def _docs(self, *sales, extra=None):
        rows = "".join(f"S{i}; Sell; ; Btc; {eur}; {btc}; {D(eur) / D(btc):.2f}; {fee}; {when} 10:00:00\n"
                       for i, (when, btc, eur, fee) in enumerate(sales))
        return reports({"Broker/Bison-CSV-Gesamt.csv": HBI + self.BUYS + rows, **(extra or {})})

    def test_sale_split_over_the_one_year_limit(self):
        # 0.02 BTC für 1.400 EUR: 0.01 lang (700 EUR), 0.01 kurz — vor Gebühren
        docs = self._docs(("2026-06-01", "0.02000000", "1400.00", "10.00"))
        report, proof = docs["steuerreport_2026.txt"], docs["steuernachweis_2026.txt"]
        self.assertIn("Veräußerungspreise außerhalb der Jahresfrist: 700.00 EUR", report)
        self.assertIn("Veräußerungspreise außerhalb der Jahresfrist: 700,00 EUR", proof)
        for text in (report, proof):
            self.assertIn("Zeile 49", text)

    def test_zero_is_shown_when_only_short_term_sales_exist(self):
        docs = self._docs(("2024-06-01", "0.01000000", "600.00", "0.00"), ("2026-06-01", "0.01000000", "700.00", "0.00"))
        self.assertIn("außerhalb der Jahresfrist: 0,00 EUR", docs["steuernachweis_2026.txt"])

    def test_years_before_2026_stay_unchanged(self):
        docs = self._docs(("2024-06-01", "0.01000000", "600.00", "0.00"))
        self.assertIn("steuernachweis_2024.txt", docs)
        for name, text in docs.items():
            self.assertNotIn("außerhalb der Jahresfrist", text, name)

    def test_nokyc_part_only_in_the_internal_file(self):
        extra = {"manual_buys.csv": HMB + "2023-02-01,0.01000000,200.00,P2P,,\n",
                 "manual_sales.csv": HMS + "2026-06-02,0.01000000,650.00,P2P,ja,\n"}
        sale = ("2026-06-01", "0.02000000", "1400.00", "0.00")
        ohne, mit = self._docs(sale), self._docs(sale, extra=extra)
        for name in ("steuerreport_2026.txt", "steuernachweis_2026.txt"):
            self.assertEqual(ohne[name], mit[name])
        self.assertIn("außerhalb der Jahresfrist (KYC und noKYC): 1,350.00 EUR", mit["nokyc_intern_2026.txt"])

    def test_property_ignores_quantities_without_purchase(self):
        from src.models import DisposalMatch, SellResult, Transaction, TxType
        from datetime import datetime, timezone
        when = datetime(2026, 6, 1, tzinfo=timezone.utc)
        tx = Transaction(when, TxType.SELL, D("0.03"), D("900"), D("30000"), D("0"), "x", "", "")
        free = DisposalMatch(when, "x", D("0.01"), D("1"), D("1"), D("1"), 900, True)
        self.assertEqual(SellResult(tx, [free], unmatched_btc=D("0.02")).proceeds_tax_free_eur, D("300"))
        self.assertEqual(SellResult(tx, [], unmatched_btc=D("0.03")).proceeds_tax_free_eur, D("0"))


class OfficialDocsTest(unittest.TestCase):
    """a-3, a-5, a-6, a-8, a-10: Was in Steuerreport und Nachweis stehen darf."""

    BASE = FxSourceTest.KYC

    @staticmethod
    def _official(docs):
        return FxSourceTest._official(docs)

    def test_same_documents_with_and_without_all_nokyc_sources(self):
        root = Path(__file__).resolve().parent.parent / "examples"
        kyc = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*")
               if p.is_file() and p.suffix in (".csv", ".json") and "reports" not in p.parts}
        nokyc_files = {"Broker/bisq.csv", "bitbox/nokyc/nokyc_wallet.csv", "transfer_zuordnung.csv"}

        def rows(name, keep):
            head, *body = kyc[name].decode("utf-8").splitlines()
            return "\n".join([head] + [l for l in body if keep(dict(zip(head.split(","), l.split(","))))]) + "\n"
        ohne = {n: b for n, b in kyc.items() if n not in nokyc_files}
        ohne["manual_buys.csv"] = rows("manual_buys.csv", lambda r: r.get("kyc", "").strip().lower() in ("ja", "1", "true")).encode()
        ohne["manual_sales.csv"] = rows("manual_sales.csv", lambda r: r.get("no_kyc", "").strip().lower() not in ("ja", "1", "true")).encode()

        def run(files):
            return self._official(reports({n: b.decode("latin-1") for n, b in files.items()}, encoding="latin-1"))
        a, b = run(ohne), run(kyc)
        self.assertTrue(a)
        self.assertEqual(a, b)

    def test_notes_only_about_files_of_the_year(self):
        # Sparrow-Wallet mit Vorgängen erst ab 2025: der Nachweis 2024 nennt sie nicht, der Steuerreport schon
        sparrow = {"wallets/spaet.csv": HSP + "2025-05-01 10:00:00,,0.01,0.01,,feed01\n"}
        ohne, mit = reports(self.BASE), reports({**self.BASE, **sparrow})
        self.assertEqual(ohne["steuernachweis_2024.txt"], mit["steuernachweis_2024.txt"])
        self.assertIn("Sparrow", mit["steuerreport_2024.txt"])

    def test_note_stays_when_the_file_is_involved(self):
        docs = reports({"wallets/kalt.csv": HSP
                        + "2023-01-10 12:00:00,,0.01,0.01,,feed01\n2024-06-01 09:00:00,Verkauf,-0.005,0.005,0.000002,feed02\n",
                        "Broker/Pocket_2023.csv": self.BASE["Broker/Pocket_2023.csv"],
                        "manual_sales.csv": HMS + "2024-06-01,0.00500000,300.00,Privatverkauf,,kalt\n"})
        self.assertIn("Format aus dem Quellcode", " ".join(docs["steuernachweis_2024.txt"].split()))

    def test_unloaded_files_do_not_name_nokyc_or_bisq(self):
        docs = reports({**self.BASE, "bitbox/alt.txt": "x", "wallets/alt.txt": "x", "Broker/unbekannt.csv": "a,b\n1,2\n"})
        for name, text in self._official(docs).items():
            self.assertNotRegex(text, r"(?i)no-?kyc|bisq|p2p", name)
            self.assertIn("NICHT geladen", " ".join(text.split()), name)

    def test_pocket_file_name_is_not_shown(self):
        files = dict(self.BASE)
        name = "Broker/Pocket_Anna_Geheim.csv"
        files[name] = files.pop("Broker/Pocket_2023.csv") + (
            "deposit,2024-02-10T10:00:00.000Z,EUR,200.00,,,,,\n"
            "exchange,2024-02-10T10:00:00.000Z,BTC,0.01000000,EUR,200.00,EUR,0,20000.00\n"
            "deposit,2024-02-10T10:00:00.000Z,EUR,200.00,,,,,\n")
        docs = self._official(reports(files))
        self.assertIn("mehrere deposit-Zeilen", " ".join(docs["steuerreport_2024.txt"].split()))
        for text in docs.values():
            self.assertNotIn("Geheim", text)

    def test_other_coins_in_a_kyc_ledger_export_make_no_nokyc_file(self):
        row = "{d},Confirmed,{c},IN,{a},0.00001,{h},{c} 1,xpub{c},EUR,100,100\n"
        docs = reports({**self.BASE, "wallets/ledger.csv": HLE
                        + row.format(d="2024-05-01T10:00:00.000Z", c="BTC", a="0.01", h="ab01")
                        + row.format(d="2024-05-02T10:00:00.000Z", c="ETH", a="1.5", h="ab02")})
        self.assertIn("steuerreport_2024.txt", docs)
        self.assertFalse([n for n in docs if n.startswith("nokyc_intern")])


class LineNoteTest(unittest.TestCase):
    """Zeile 49: Bedingung laut Vordruck, ELSTER-Hilfe ohne sie; nur Bitcoin. Hinweise unbeteiligter Dateien (a-3)."""

    LONG = {"Broker/Bison-CSV-Gesamt.csv": HBI + "B1; Buy; ; Btc; 250.00; 0.01000000; 25000.00; 0; 2023-05-01 10:00:00\n"
            "S1; Sell; ; Btc; 700.00; 0.01000000; 70000.00; 0; {y}-06-01 10:00:00\n"}

    def _proof(self, year):
        return reports({n: t.replace("{y}", str(year)) for n, t in self.LONG.items()})[f"steuernachweis_{year}.txt"]

    def test_wording_depends_on_the_year(self):
        new, old = self._proof(2026), self._proof(2025)
        self.assertIn("  Gewinn in Anlage SO anzugeben:    NEIN (kein steuerpflichtiger Vorgang,", new)
        self.assertIn("Zeile 49, hier nur Bitcoin. Laut Vordruck nur bei Eintragungen", new)
        self.assertIn("die ELSTER-Hilfe nennt diese Bedingung nicht", new)
        self.assertIn("  In Anlage SO anzugeben:           NEIN (kein steuerpflichtiger Vorgang,", old)
        self.assertNotIn("ELSTER", old)

    def test_double_export_and_unconfirmed_of_other_files_stay_out(self):
        buy = "1,21bitcoin,Depot,01.05.2022 10:00:00,BTC,0.02000000,EUR,700.00,EUR,0.00,trade,,\n"
        docs = reports({**{n: t.replace("{y}", "2026") for n, t in self.LONG.items()},
                        "wallets/a.csv": HSP + "2023-05-01 10:00:00,,0.01,0.01,,feed01\nUnconfirmed,,0.02,0.03,,feed02\n",
                        "Broker/21bitcoin-2022.csv": H21 + buy, "Broker/21bitcoin-gesamt.csv": H21 + buy})
        report, proof = (" ".join(docs[f"{n}_2026.txt"].split()) for n in ("steuerreport", "steuernachweis"))
        for text in ("unbestätigte Transaktion(en) nicht gebucht", "überlappende Exporte?"):
            self.assertIn(text, report)
            self.assertNotIn(text, proof)


class RoundTwoTest(unittest.TestCase):
    """r2b-1 bis r2b-8: Lücken in den Korrekturen der ersten Runde."""

    BUY23 = "1,21bitcoin,Depot,01.05.2023 10:00:00,BTC,0.02000000,EUR,500.00,EUR,0.00,trade,,\n"
    SELF = "2024-01-05T12:20:00+01:00,sent_to_yourself,100000,satoshi,50000,satoshi,bc1qx,aa01,\n"

    @staticmethod
    def _flat(text):
        return " ".join(text.split())

    def test_fee_without_purchase_is_flagged_in_the_proof(self):
        docs = reports({"bitbox/a.csv": HBB + self.SELF, "Broker/Bison-CSV-Gesamt.csv": HBI
                        + "B1; Buy; ; Btc; 250.00; 0.01000000; 25000.00; 0; 2022-05-01 10:00:00\n"
                        + "S1; Sell; ; Btc; 500.00; 0.01000000; 50000.00; 0; 2024-06-01 10:00:00\n"})
        text = self._flat(docs["steuernachweis_2024.txt"])
        self.assertIn("ACHTUNG: Bei 1 Veräußerung(en) (Verkäufe und Gebührenanteile)", text)
        self.assertIn("insgesamt 0.00050000 BTC", text)
        self.assertNotIn("ALLE Veräußerungen", text)

    def test_same_open_quantity_in_both_documents(self):
        docs = reports({"bitbox/a.csv": HBB + self.SELF, "Broker/Bison-CSV-Gesamt.csv": HBI
                        + "S1; Sell; ; Btc; 500.00; 0.01000000; 50000.00; 0; 2024-06-01 10:00:00\n"})
        self.assertIn("Ohne Zuordnung bleiben insgesamt 0.01050000 BTC", self._flat(docs["steuernachweis_2024.txt"]))
        self.assertIn("ACHTUNG: 0.01050000 BTC ohne Anschaffungs-Zuordnung", docs["steuerreport_2024.txt"])

    def test_file_notes_stay_when_a_disposal_is_open(self):
        docs = reports({"wallets/kalt.csv": HSP + "2023-05-01 10:00:00,,-0.01,0,0.00001,feed01\n",
                        "bitbox/a.csv": HBB + "2023-05-01T12:20:00+02:00,received,1000000,satoshi,,,bc1qx,feed01,\n",
                        "manual_sales.csv": HMS + "2024-06-01,0.01000000,300.00,Privatverkauf,,a\n"})
        self.assertIn("Format aus dem Quellcode", self._flat(docs["steuernachweis_2024.txt"]))

    def test_line_49_counts_fees_and_names_what_is_missing(self):
        # 2026: Auszahlungsgebühr aus einem Lot von 2023, dazu ein teils ungedeckter Verkauf (0,005 von 0,01 BTC)
        kyc = {"Broker/21bitcoin-gesamt.csv": H21 + self.BUY23
               + "2,21bitcoin,Depot,01.06.2026 10:00:00,,,BTC,0.01000000,BTC,0.01000000,withdrawal,,\n",
               "bitbox/a.csv": HBB + "2026-06-01T12:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n",
               "Broker/Bison-CSV-Gesamt.csv": HBI
               + "B1; Buy; ; Btc; 100.00; 0.00500000; 20000.00; 0; 2023-05-01 10:00:00\n"
               + "S1; Sell; ; Btc; 700.00; 0.01000000; 70000.00; 0; 2026-06-02 10:00:00\n"}
        nokyc = {"manual_buys.csv": HMB + "2023-02-01,0.01000000,200.00,P2P,,\n",
                 "manual_sales.csv": HMS + "2026-06-02,0.01000000,650.00,P2P,ja,\n"}
        import csv
        with open(Path(__file__).resolve().parent.parent / "src/data/btc_eur_daily.csv", encoding="utf-8") as fh:
            rate = next(D(r[1]) for r in csv.reader(fh) if r and r[0] == "2026-06-01")
        fee = (rate * D("0.01")).quantize(D("0.01"))
        docs = reports({**kyc, **nokyc})
        de = f"{D('350') + fee:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        self.assertIn(f"außerhalb der Jahresfrist: {D('350') + fee:,.2f} EUR", docs["steuerreport_2026.txt"])
        self.assertIn(f"außerhalb der Jahresfrist: {de} EUR", docs["steuernachweis_2026.txt"])
        self.assertIn(f"(KYC und noKYC): {D('1000') + fee:,.2f} EUR", docs["nokyc_intern_2026.txt"])
        for name in ("steuerreport_2026.txt", "steuernachweis_2026.txt", "nokyc_intern_2026.txt"):
            self.assertIn("ohne Mengen ohne Anschaffungsdaten", docs[name], name)

    def test_rate_source_of_a_sale_and_of_a_collected_import(self):
        eur = {"Broker/21bitcoin-gesamt.csv": H21 + self.BUY23}
        sale = "exchange,2026-06-01T10:00:00.000Z,CHF,600.00,BTC,0.01000000,CHF,0,60000.00\n"
        self.assertIn(fx_rates.SOURCE_LABEL, reports({**eur, "Broker/Pocket_2026.csv": HPO + sale,
                                      "bitbox/a.csv": HBB + "2026-05-01T12:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n"})
                      ["steuernachweis_2026.txt"].replace("\n      ", " "))
        trades = ('"Trade","0.02","BTC","1000.00","USD","","","Konto","","","05.03.2023 12:00:00",""\n'
                  '"Trade","1200.00","EUR","0.02","BTC","","","Konto","","","05.06.2026 12:00:00",""\n')
        proof = reports({"Broker/cointracking.csv": HCT + trades})["steuernachweis_2026.txt"].replace("\n      ", " ")
        self.assertIn(fx_rates.SOURCE_LABEL, proof)

    def test_stations_of_one_day_in_the_order_of_the_way(self):
        docs = reports({"manual_buys.csv": HMB + "2024-03-05,0.01000000,580.00,Coinbase Kauf,ja,\n",
                        "bitbox/hot.csv": HBB + "2024-03-05T09:30:00+01:00,received,1000000,satoshi,,,bc1qx,ab01,\n"
                        + "2024-03-05T10:15:00+01:00,sent,990000,satoshi,10000,satoshi,bc1qy,ab02,\n",
                        "bitbox/cold.csv": HBB + "2024-03-05T10:20:00+01:00,received,990000,satoshi,,,bc1qy,ab02,\n"
                        + "2024-09-05T10:20:00+02:00,sent,400000,satoshi,,,bc1qz,ab03,Schenkung Neffe\n"})
        table = section(docs["steuernachweis_2024.txt"], "UMBUCHUNGEN DER ABGEGEBENEN EINHEITEN")
        rows = [l for l in table.splitlines() if l.startswith("  2024-03-05")]
        self.assertEqual(len(rows), 2)
        self.assertRegex(rows[1], r"BitBox-Wallet \d +BitBox-Wallet \d")

    def test_deeply_nested_fx_cache_is_named(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fx_cache.json"
            path.write_text("[" * 200000, encoding="utf-8")
            with mock.patch.object(fx_rates, "CACHE_FILE", path):
                with self.assertRaisesRegex(RuntimeError, "fx_cache.json: kein gültiges JSON"):
                    fx_rates._load_cache()


class RoundTwoPrivacyTest(unittest.TestCase):
    """r2a: Ein noKYC-Zusatz ändert kein offizielles Dokument, auch nicht über Namen und Hinweise."""

    KYC = {"Broker/Bison-CSV-Gesamt.csv": HBI
           + "B1; Buy; ; Btc; 250.00; 0.01000000; 25000.00; 0; 2023-01-01 10:00:00\n"
           + "S1; Sell; ; Btc; 500.00; 0.01000000; 50000.00; 0; 2024-06-01 10:00:00\n"}
    HBP = ("Blockpit ID,Timestamp,Source Type,Source Name,Integration,Transaction Type,Outgoing Asset,Outgoing Amount,"
           "Incoming Asset,Incoming Amount,Fee Asset,Fee Amount,Transaction ID,Note\n")

    @staticmethod
    def _ct(account, date="06.03.2024 12:00:00", typ="Trade"):
        return f'"{typ}","0.01","BTC","500.00","EUR","","","{account}","","","{date}",""\n'

    def _same(self, nokyc, kyc=None, needle=None):
        """Offizielle Dokumente mit und ohne `nokyc` gleich; `needle` steht intern bzw. offiziell drin."""
        base = {**self.KYC, **(kyc or {})}
        docs = reports({**base, **nokyc})
        plain = reports(base)
        self.assertEqual(FxSourceTest._official(plain), FxSourceTest._official(docs))
        return docs

    def test_account_names(self):
        for name in ("noKYC Kasse", "no-kyc", "P2P ohne KYC", "Robo Sats", "Hodl-Hodl", "Bisq", "Privatkaeufe ueber Robosats"):
            with self.subTest(name):
                docs = self._same({"Broker/cointracking_a.csv": HCT + self._ct(name)})
                self.assertIn(name[:24].strip(), docs["nokyc_intern_2024.txt"])

    def test_both_blockpit_names_count(self):
        for source, own in (("Custom CSV", "Bisq"), ("Manual", "noKYC Kasse"), ("Bisq", "Mein Konto")):
            with self.subTest(own):
                row = f"1,06.03.2024 12:00:00,x,{source},{own},Trade,EUR,500,BTC,0.01,,,,\n"
                self._same({"Broker/blockpit.csv": self.HBP + row})
        docs = reports({**self.KYC, "Broker/blockpit.csv":
                        self.HBP + "1,06.03.2024 12:00:00,x,Kraken,Mein Depot,Trade,EUR,500,BTC,0.01,,,,\n"})
        self.assertIn("Kraken", docs["steuerreport_2024.txt"])         # neutraler Name bei KYC
        self.assertNotIn("Mein Depot", docs["steuerreport_2024.txt"])

    def test_overlapping_mixed_files_keep_the_official_note(self):
        a, b = self._ct("Kraken"), self._ct("Bisq", "07.03.2024 12:00:00")
        files = ("Broker/cointracking_a.csv", "Broker/cointracking_b.csv")
        docs = self._same({f: HCT + a + b for f in files}, {f: HCT + a for f in files})
        self.assertIn("Sammelimport: 1 Transaktion(en)", " ".join(docs["steuerreport_2024.txt"].split()))
        self.assertIn("Sammelimport: 1 Transaktion(en)", " ".join(docs["nokyc_intern_2024.txt"].split()))

    def test_ledger_exports_without_xpub_are_counted_per_class(self):
        head = "Operation Date,Status,Currency Ticker,Operation Type,Operation Amount,Operation Fees,Operation Hash,Account Name\n"
        row = "2024-02-01T10:00:00.000Z,Confirmed,BTC,IN,0.001,0,{},{}\n"
        docs = self._same({"wallets/nokyc/l3.csv": head + row.format("h3", "C")},
                          {"wallets/l1.csv": head + row.format("h1", "A"), "wallets/l2.csv": head + row.format("h2", "B")})
        self.assertIn("Ledger: 2 Exporte ohne „Account xpub“", " ".join(docs["steuerreport_2024.txt"].split()))

    def test_ledger_numbers_do_not_depend_on_nokyc_accounts(self):
        row = "2024-0{}-01T10:00:00.000Z,Confirmed,BTC,IN,0.001,0,{},{},{},EUR,0,0\n"
        kyc = {"wallets/l1.csv": HLE + row.format(2, "h1", "Bitcoin", "xpubM") + row.format(3, "h2", "Bitcoin #2", "xpubZ")}
        self._same({"wallets/nokyc/l3.csv": HLE + row.format(2, "h3", "Bitcoin", "xpubA")}, kyc)
        self._same({"wallets/nokyc/l3.csv": HLE + row.format(2, "h3", "Bitcoin (2)", "xpubA")},
                   {"wallets/l1.csv": HLE + row.format(2, "h1", "Bitcoin", "xpubM") + row.format(3, "h2", "Bitcoin", "xpubZ")})
        with self.assertRaisesRegex(ValueError, "KYC- und im noKYC-Bestand"):       # derselbe xpub in beiden Klassen
            reports({**kyc, "wallets/nokyc/l3.csv": HLE + row.format(2, "h3", "Bitcoin", "xpubM")})

    def test_line_number_of_a_mixed_file_stays_internal(self):
        kyc = self._ct("Kraken") + self._ct("Kraken", "08.03.2024 12:00:00", "Weird")
        self._same({"Broker/cointracking_a.csv": HCT + self._ct("Bisq", "07.03.2024 12:00:00") + kyc},
                   {"Broker/cointracking_a.csv": HCT + kyc})

    def test_misplaced_nokyc_files_are_reported_internally(self):
        for name in ("Broker/nokyc_export.csv", "nokyc.csv", "bitbox/no-kyc/w.csv", "wallets/ohne kyc/w.csv",
                     "Broker/nokyc/cointracking.csv"):
            with self.subTest(name):
                docs = self._same({name: HBB})
                self.assertIn("NICHT geladen", docs["nokyc_intern_2024.txt"])
        docs = reports({**self.KYC, "Broker/2024/strike_1.csv": "x\n"})
        self.assertIn("NICHT geladen", docs["steuerreport_2024.txt"])

    def test_notes_about_later_years_stay_out_of_the_proof(self):
        """r2a-10: Doppelte Zeilen erst 2025, der Nachweis 2024 nennt sie nicht."""
        late = self._ct("Kraken", "06.03.2025 12:00:00")
        docs = reports({**self.KYC, "Broker/cointracking_a.csv": HCT + late, "Broker/cointracking_b.csv": HCT + late})
        self.assertNotIn("Sammelimport", docs["steuernachweis_2024.txt"])
        self.assertIn("Sammelimport: 1 Transaktion(en)", " ".join(docs["steuerreport_2025.txt"].split()))

    def test_file_with_only_foreign_tickers_is_reported(self):
        """r2a-11, r3b-6: Ein zweites Kürzel für Bitcoin steht im Report, reines Ether nur im Log."""
        docs = reports({**self.KYC, "wallets/l1.csv":
                        HLE + "2024-02-01T10:00:00.000Z,Confirmed,XBT,IN,0.001,0,h1,Konto,xpubM,EUR,0,0\n"})
        self.assertIn("unbekannten Kürzel für Bitcoin", " ".join(docs["steuerreport_2024.txt"].split()))

    def test_unused_value_column_names_no_rate_source(self):
        """r2a-13: Kauf und Verkauf in EUR, der Wert in USD wird nicht gebraucht."""
        full = ('"Type","Buy","Cur.","Value in BTC","Value in USD","Sell","Cur.","Value in BTC","Value in USD","Spread","Exchange",'
                '"Group","Date"\n')
        docs = reports({"Broker/cointracking_a.csv": full
                        + '"Trade","0.01","BTC","0.01","300.00","270.00","EUR","0.01","300.00","","Kraken","","05.03.2023 12:00:00"\n'
                        + '"Trade","500.00","EUR","0.01","540.00","0.01","BTC","0.01","540.00","","Kraken","","05.06.2024 12:00:00"\n'})
        self.assertIn("Kraken", docs["steuernachweis_2024.txt"])
        self.assertNotIn("Zentralbank", docs["steuernachweis_2024.txt"])


class RoundThreeTest(unittest.TestCase):
    """Runde 3: Wo der Nutzer „noKYC“ hinschreibt, zählt der Vorgang nie still als KYC (r3a), dazu r3b."""

    KYC = {"Broker/21bitcoin-gesamt.csv": H21 + "1,21bitcoin,Depot,10.01.2023 10:00:00,BTC,0.02000000,EUR,700.00,EUR,0.00,trade,,\n"}
    BB = "2024-0{m}-01T10:00:00+01:00,{t},{a},satoshi,{f},satoshi,bc1qx,{h},{n}\n"

    def same(self, base: dict, extra: dict):
        """Offizielle Dateien mit und ohne noKYC-Zusatz sind gleich."""
        def official(files):
            return {n: t for n, t in reports(files, "--csv").items() if "intern" not in n}
        self.assertEqual(official(base), official({**base, **extra}))

    def stops(self, files: dict, *words: str):
        with self.assertRaises(ValueError) as cm:
            reports(files)
        for w in words:
            self.assertIn(w, str(cm.exception))
        return cm.exception

    # ── manuelle Tabellen (r3a-1) ──

    def test_sale_note_says_nokyc_but_column_is_empty(self):
        row = "2024-06-15,0.01,600.00,{note},{flag},\n"
        for note in ("Verkauf noKYC", "ohne KYC an Freund"):
            self.stops({**self.KYC, "manual_sales.csv": HMS + row.format(note=note, flag="")}, "no_kyc", "Zeile 2")
        docs = reports({**self.KYC, "manual_sales.csv": HMS + row.format(note="kein noKYC", flag="")})
        self.assertIn("steuernachweis_2024.txt", docs)
        docs = reports({**self.KYC, "manual_sales.csv": HMS + row.format(note="Verkauf noKYC", flag="nein")})
        self.assertIn("steuernachweis_2024.txt", docs)

    def test_flag_column_is_read_strictly(self):
        row = "2024-06-15,0.01,600.00,privat,{},\n"
        for flag in ("ja", "WAHR", "j", "x", "1"):
            docs = reports({**self.KYC, "manual_buys.csv": HMB + "2023-01-05,0.02,600,x,,\n", "manual_sales.csv": HMS + row.format(flag)})
            self.assertNotIn("600,00", docs.get("steuerreport_2024.txt", ""), flag)
            self.assertNotIn("steuernachweis_2024.txt", docs, flag)
        self.stops({**self.KYC, "manual_sales.csv": HMS + row.format("noKYC")}, "no_kyc", "nokyc")
        self.stops({**self.KYC, "manual_buys.csv": HMB + "2023-01-05,0.02,600,x,vielleicht,\n"}, "kyc", "Zeile 2")
        docs = reports({"manual_buys.csv": HMB + "2023-01-05,0.02,600,x,WAHR,\n"})
        self.assertIn("0.02000000", docs["steuerreport_2023.txt"])

    # ── Kontonamen, Gruppen, Notizen (r3a-2, r3a-3) ──

    def test_nokyc_account_in_a_kyc_ledger_file_stops(self):
        row = "2024-05-01T10:00:00.000Z,Confirmed,{c},IN,0.07,0.0001,h{n},{name},xpub{n},EUR,0,0\n"
        kyc = row.format(c="BTC", n=1, name="Bitcoin 1")
        for name in ("Bitcoin noKYC", "RoboSats", "KYC-frei"):
            e = self.stops({**self.KYC, "wallets/l.csv": HLE + kyc + row.format(c="BTC", n=2, name=name)}, name)
            self.assertIsInstance(e, parsers.PrivateError)
        reports({**self.KYC, "wallets/l.csv": HLE + kyc + row.format(c="ETH", n=2, name="noKYC")})
        docs = reports({**self.KYC, "wallets/nokyc/l.csv": HLE + row.format(c="BTC", n=2, name="Bitcoin noKYC")})
        self.assertIn("nokyc_intern_2023.txt", docs)

    def test_group_or_comment_says_nokyc_is_reported_internally(self):
        row = '"Trade","0.03","BTC","1500","EUR","","","","{g}","{c}","02.03.2024 10:00:00","{t}"\n'
        for g, c in (("noKYC", ""), ("", "Bisq Trade 1234")):
            docs = reports({**self.KYC, "Broker/cointracking.csv": HCT + row.format(g=g, c=c, t="t1")})
            intern = " ".join(docs["nokyc_intern_2024.txt"].split())
            self.assertIn("nennen in Gruppe, Label oder Kommentar noKYC", intern)
            for n, text in docs.items():
                if "intern" not in n:
                    self.assertNotIn("nokyc", text.lower(), n)
        docs = reports({**self.KYC, "Broker/cointracking.csv": HCT + row.format(g="Sparplan", c="normal", t="t1")})
        self.assertFalse([n for n in docs if n.startswith("nokyc_intern")])

    def test_wallet_note_says_nokyc_is_reported_internally(self):
        docs = reports({**self.KYC, "bitbox/kasse.csv": HBB + self.BB.format(m=3, t="received", a=100000, f=0, h="aa", n="noKYC Kauf")})
        self.assertIn("nennen in der Notiz noKYC", " ".join(docs["nokyc_intern_2023.txt"].split()))
        for n, text in docs.items():
            if "intern" not in n:
                self.assertNotIn("nokyc", text.lower(), n)

    # ── Meldungen und Zeiten je Klasse (r3a-4 bis r3a-8) ──

    def test_misplaced_files_of_nokyc_platforms_stay_internal(self):
        for path in ("Broker/Bisq/x.csv", "Broker/robosats-export.csv", "robosats.csv", "bitbox/Peach/x.csv", "wallets/robosats/x.csv"):
            with self.subTest(path):
                self.same({**self.KYC, "bitbox/kasse.csv": HBB + self.BB.format(m=3, t="received", a=1000, f=0, h="aa", n="")}, {path: "a,b\n1,2\n"})

    def test_empty_file_note_counts_kyc_rows_only(self):
        eth = '"Trade","1","ETH","1500","EUR","","","{x}","","","02.03.2024 10:00:00","{t}"\n'
        btc = '"Trade","0.03","BTC","1500","EUR","","","Bisq","","","02.03.2024 10:00:00","t9"\n'
        kraken = HCT + eth.format(x="Kraken", t="t1")
        base = reports({**self.KYC, "Broker/cointracking.csv": kraken}, "--csv")
        self.assertIn("enthält 1 Datenzeile(n)", " ".join(base["steuerreport_2023.txt"].split()))
        for more in (eth.format(x="Bisq", t="t2") * 2, btc):
            docs = reports({**self.KYC, "Broker/cointracking.csv": kraken + more}, "--csv")
            for n in base:
                if "intern" not in n:
                    self.assertEqual(base[n], docs[n], n)
        self.same(self.KYC, {"Broker/cointracking.csv": HCT + eth.format(x="Bisq", t="t2")})

    def test_nokyc_source_does_not_move_a_kyc_time(self):
        """r3a-6: Ortszeit in der doppelten Stunde (27.10.2024), die andere Lesart steht in einer noKYC-Wallet."""
        electrum = ("transaction_hash,label,confirmations,value,fiat_value,fee,fiat_fee,timestamp\n"
                    "ab01,,100,0.01,,,,2024-10-26 10:00:00\nab02,,100,-0.0051,,0.0001,,2024-10-27 02:30\n")
        electrum = electrum.replace("26 10:00:00", "26 10:00")
        kyc = {**self.KYC, "wallets/el.csv": electrum}
        with tempfile.TemporaryDirectory() as tmp:
            def times(files):
                for name, text in files.items():
                    f = Path(tmp) / name
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(text, encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    return [t.date for t in main.load_all_transactions(Path(tmp)) if t.source.startswith("electrum:")]
            before = times(kyc)
            other = HBB + "2024-10-27T01:30:00+00:00,received,500000,satoshi,0,satoshi,bc1qx,ab02,\n"
            self.assertEqual(before, times({"bitbox/nokyc/geheim.csv": other}))
            self.assertNotEqual(before, times({"bitbox/kyc2.csv": other}))      # dieselbe Klasse: weiter korrigiert

    def test_account_named_manual_does_not_change_the_kyc_result(self):
        sale = {"Broker/cointracking.csv": HCT + '"Trade","0.05","BTC","1500","EUR","","","manual","","","02.03.2024 10:00:00","t1"\n',
                "manual_sales.csv": HMS + "2024-06-15,0.01,600.00,privat,,\n"}
        self.same(sale, {"manual_buys.csv": HMB + "2023-01-05,0.02,600,x,,\n"})

    def test_empty_nokyc_trezor_file_keeps_the_official_note(self):
        head = "Timestamp,Date,Time,Type,Transaction ID,Fee,Fee unit,Address,Label,Amount,Amount unit,Fiat (EUR),Other\n"
        row = "{ts},1/1/2024,10:00,RECV,{h},,,bc1q,,0.01,BTC,1,\n"
        a, b = "wallets/konto-1_20240101T000000.csv", "wallets/konto-1_20250101T000000.csv"
        base = {**self.KYC, a: head + row.format(ts=1704103200, h="aa"), b: head + row.format(ts=1706781600, h="bb")}
        docs = reports(base)
        self.assertIn("ergeben dieselbe Wallet", " ".join(docs["steuerreport_2023.txt"].split()))
        self.same(base, {"wallets/nokyc/konto-1_20260101T000000.csv": head})

    # ── Namensregel in beide Richtungen (r3a-9, r3b-1) ──

    def test_names_that_are_not_nokyc(self):
        for name in ("cointracking ohne noKYC.csv", "Wallets ohne no-KYC.zip", "Kraken (nicht noKYC)", "kein_nokyc"):
            self.assertFalse(parsers.is_nokyc_name(name), name)
        for name in ("Kraken, KYC, frei verfügbar", "Kraken bis Q3 2024", "Bisquit", "Peachtree Bank", "Impeachment Fund", "KYC No. 2"):
            self.assertFalse(parsers.is_nokyc_account(name), name)
        for name in ("Bisq", "Bisq2", "BisqEasy", "Mein Bisq-Konto", "PeachBitcoin", "Geld im Peach", "Robo Sats", "robo_sats", "Hodl-Hodl",
                     "HodlHodl", "Agora Desk", "lnp2pBot", "lnp2p bot", "KYC-less", "Wallet KYC: no", "noKYC, nicht KYC"):
            self.assertTrue(parsers.is_nokyc_account(name), name)

    # ── Richtigkeit (r3b) ──

    def test_ledger_labels_stay_unique_within_nokyc(self):
        row = "2024-05-0{n}T10:00:00.000Z,Confirmed,BTC,IN,0.0{n},0.0001,h{n},{name},xpub{n},EUR,0,0\n"
        files = {"wallets/k.csv": HLE + row.format(n=1, name="Bitcoin"),
                 "wallets/nokyc/n.csv": HLE + row.format(n=2, name="Bitcoin") + row.format(n=3, name="Bitcoin (2)")}
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                f = Path(tmp) / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                txs = main.load_all_transactions(Path(tmp))
        self.assertEqual(len({t.source for t in txs}), 3)
        self.assertEqual({t.source for t in txs if not t.no_kyc}, {"ledger:Bitcoin"})

    def test_renamed_account_in_a_second_export_stops(self):
        row = '"Trade","0.03","BTC","1500","EUR","","","{x}","","","02.03.2024 10:00:00","{t}"\n'
        for tx in ("t1", ""):
            e = self.stops({**self.KYC, "Broker/cointracking_a.csv": HCT + row.format(x="Kasse", t=tx),
                            "Broker/cointracking_b.csv": HCT + row.format(x="noKYC Kasse", t=tx)}, "umbenannt")
            self.assertIsInstance(e, parsers.PrivateError)

    def test_memory_error_is_not_blamed_on_the_file(self):
        from unittest import mock
        module = mock.Mock()
        module.parse.side_effect = MemoryError()
        with self.assertRaises(MemoryError):
            main._parse_file("Bison", module, Path("x.csv"))

    def test_ledger_file_with_only_ether_is_a_log_note(self):
        docs = reports({**self.KYC, "wallets/l.csv": HLE + "2024-02-01T10:00:00.000Z,Confirmed,ETH,IN,1,0,h1,Eth,xpubE,EUR,0,0\n"})
        self.assertNotIn("keine davon", " ".join(docs["steuerreport_2023.txt"].split()))
        self.assertNotIn("Kryptowährungen übersprungen", " ".join(docs["steuerreport_2023.txt"].split()))


class RoundFourTest(unittest.TestCase):
    """Runde 4: doppelt geladene Quellen in beiden Klassen, Schreibweisen, Hinweise (r4a, r4b) und Proben,
    dass ehrliche Eingaben nicht abbrechen."""

    KYC, BB, same, stops = RoundThreeTest.KYC, RoundThreeTest.BB, RoundThreeTest.same, RoundThreeTest.stops
    CT = '"{t}","{b}","{bc}","{s}","{sc}","","","{x}","{g}","{c}","02.03.2024 10:00:00","{id}"\n'
    SENT = "2024-05-01T10:00:00+02:00,sent,100000,satoshi,200,satoshi,bc1qx,ab01,\n"
    GOT = "2024-04-01T10:00:00+02:00,received,500000,satoshi,,satoshi,bc1qx,ab00,\n"

    def buy(self, account: str, tx: str = "", **kw) -> str:
        return self.CT.format(**{"t": "Trade", "b": "0.03", "bc": "BTC", "s": "1500", "sc": "EUR", "x": account, "g": "", "c": "", "id": tx, **kw})

    def intern(self, files: dict) -> str:
        """Text aller nokyc_intern; die offiziellen Dokumente dürfen den Hinweis nicht tragen."""
        docs = reports(files)
        for n, text in docs.items():
            if "intern" not in n:
                self.assertNotRegex(text.lower(), "nokyc|bisq|robosats", n)
        return " ".join(" ".join(t.split()) for n, t in docs.items() if n.startswith("nokyc_intern"))

    # ── dieselbe Quelle in beiden Klassen (r4a-1) ──

    def test_same_wallet_as_kyc_and_nokyc_stops(self):
        bitbox = {"bitbox/nokyc/tresor.csv": HBB + self.GOT + self.SENT}
        sparrow = HSP + "2024-04-01 08:00:00,,0.005,0.005,,ab00\n2024-05-01 08:00:00,,-0.001002,0.003998,0.000002,ab01\n"
        for name, text in (("bitbox/tresor (1).csv", HBB + self.GOT + self.SENT), ("bitbox/alt.csv", HBB + self.SENT),
                           ("wallets/sparrow.csv", sparrow)):
            e = self.stops({**self.KYC, **bitbox, name: text}, "denselben Vorgang vom 2024-05-01")
            self.assertIsInstance(e, parsers.PrivateError)

        # Sammelimport ohne Angabe der Gebühr: gleich ist nur die Menge
        head = ('"Type","Buy Amount","Buy Currency","Sell Amount","Sell Currency","Fee","Fee Currency","Exchange","Trade-Group",'
                '"Comment","Date","Liquidity pool (optional)","Tx-ID (optional)"\n')
        row = '"Withdrawal","","","0.001","BTC","","","Kasse","","","01.05.2024 10:00:00","","ab01"\n'
        self.stops({**self.KYC, **bitbox, "Broker/cointracking.csv": head + row}, "denselben Vorgang vom 2024-05-01")

    def test_same_trade_as_kyc_and_nokyc_stops(self):
        bisq = (Path(__file__).parent / "fixtures/bisq_en.csv").read_text(encoding="utf-8")
        row = self.buy("Handel", b="0.01", s="615").replace("02.03.2024 10:00:00", "15.03.2024 14:22:10")
        self.stops({**self.KYC, "Broker/bisq.csv": bisq, "Broker/cointracking.csv": HCT + row}, "denselben Vorgang vom 2024-03-15")

    def test_only_equal_deposits_are_reported_internally(self):
        base = {**self.KYC, "bitbox/a.csv": HBB + self.GOT}
        extra = {"bitbox/nokyc/b.csv": HBB + self.GOT}
        self.assertIn("enthalten dieselben Eingänge (1)", self.intern({**base, **extra}))
        self.same(base, extra)

    def test_renamed_account_with_a_deposit_only_stops(self):
        row = self.CT.format(t="Deposit", b="0.05", bc="BTC", s="", sc="", x="{x}", g="", c="", id="")
        self.stops({**self.KYC, "Broker/cointracking_a.csv": HCT + row.format(x="Kasse"),
                    "Broker/cointracking_b.csv": HCT + row.format(x="Kasse noKYC")}, "umbenannt", "in eine Datei", "Konto „Kasse“, KYC")

    def test_notes_about_files_do_not_reach_unrelated_documents(self):
        """Code-Review: keine Ordnerliste in offiziellen Dokumenten. Ein unbekanntes Bitcoin-Kürzel steht in jedem Nachweis:
        Die übersprungene Zeile kann ein Abgang sein."""
        row = "2024-05-01T10:00:00.000Z,Confirmed,{c},IN,0.07,0.0001,h{n},Bitcoin 1,xpub1,EUR,0,0\n"
        docs = reports({"Broker/21bitcoin-gesamt.csv": self.KYC["Broker/21bitcoin-gesamt.csv"]
                        + "2,21bitcoin,Depot,10.06.2023 10:00:00,EUR,500.00,BTC,0.01000000,EUR,0.00,trade,,\n",
                        "wallets/l.csv": HLE + row.format(c="BTC", n=1) + row.format(c="XBT", n=2), "verkaeufe.csv": "a,b\n1,2\n"})
        self.assertIn("unbekannten Kürzel", " ".join(docs["steuernachweis_2023.txt"].split()))
        self.assertIn("unbekannten Kürzel", " ".join(docs["steuerreport_2023.txt"].split()))
        for n, text in docs.items():
            if "intern" not in n:
                self.assertNotIn("transfer_zuordnung", text, n)

    def test_honest_equal_transactions_do_not_stop(self):
        # gleicher Kauf in KYC- und noKYC-Konto EINER Datei
        reports({"Broker/cointracking.csv": HCT + self.buy("Kraken") + self.buy("Bisq")})
        # … auch wenn eine zweite, überlappende Datei beide Konten noch einmal enthält
        both = HCT + self.buy("Kraken") + self.buy("Bisq")
        reports({"Broker/cointracking_2024.csv": both, "Broker/cointracking_gesamt.csv": both})
        # zwei Eingänge gleicher Höhe mit verschiedener TX-ID in zwei Dateien
        head = ('"Type","Buy Amount","Buy Currency","Sell Amount","Sell Currency","Fee","Fee Currency","Exchange","Trade-Group",'
                '"Comment","Date","Liquidity pool (optional)","Tx-ID (optional)"\n')
        row = '"Deposit","0.05","BTC","","","","","{x}","","","02.03.2024 10:00:00","","{id}"\n'
        reports({**self.KYC, "Broker/cointracking_a.csv": head + row.format(x="Kraken", id="t1"),
                 "Broker/cointracking_b.csv": head + row.format(x="Bisq", id="t2")})
        # KYC-Wallet zahlt an die noKYC-Wallet, gleiche TX-ID
        reports({**self.KYC, "bitbox/a.csv": HBB + self.GOT + self.SENT,
                 "bitbox/nokyc/b.csv": HBB + "2024-05-01T10:00:00+02:00,received,100000,satoshi,,satoshi,bc1qy,ab01,\n"})
        # derselbe Tag, dieselbe Menge, derselbe Betrag in manual_buys.csv
        reports({"manual_buys.csv": HMB + "2024-01-05,0.01,400,a,ja,\n2024-01-05,0.01,400,b,,\n"})

    # ── Schreibweisen (r4a-2, r4b-1) ──

    def test_spellings(self):
        for name in ("KYC-freie Käufe", "KYC-freier Kauf", "KYC-los P2P", "KYC less", "kyc_less.csv", "Zero KYC", "zero-kyc.csv", "Konto KYC: no"):
            self.assertTrue(parsers.is_nokyc_name(name), name)
        for name in ("Coinbase KYC: No. 5", "KYC: No 12", "KYC-Freigabe erteilt", "KYC-Losung", "KYC: Nov 2024", "KYC no 7"):
            self.assertFalse(parsers.is_nokyc_name(name), name)

    # ── Hinweise nur intern (r4a-3, r4a-5, r4a-7) ──

    def test_platform_in_a_note_is_reported_internally(self):
        sale = "2024-06-15,0.01,600.00,Verkauf {n},{f},\n"
        hint = "nennt eine noKYC-Plattform, die Spalte no_kyc ist leer"
        self.assertIn(hint, self.intern({**self.KYC, "manual_sales.csv": HMS + sale.format(n="über Bisq", f="")}))
        self.assertNotIn(hint, self.intern({**self.KYC, "manual_sales.csv": HMS + sale.format(n="über Bisq", f="nein")}))
        self.assertIn("die Spalte kyc sagt aber ja", self.intern({"manual_buys.csv": HMB + "2023-01-05,0.02,600,noKYC RoboSats,ja,\n"}))
        self.assertIn("nennen in der Notiz noKYC", self.intern(
            {**self.KYC, "bitbox/a.csv": HBB + self.BB.format(m=3, t="received", a=100000, f=0, h="aa", n="RoboSats Kauf")}))
        self.assertIn("Der Name nennt eine noKYC-Plattform", self.intern({**self.KYC, "bitbox/Bisq-Wallet.csv": HBB + self.GOT}))

    def test_group_says_nokyc_on_a_row_without_booking(self):
        row = self.buy("Bargeld", s="1500", sc="USDT", g="noKYC", c="Kauf")
        self.assertIn("nennen in Gruppe, Label oder Kommentar noKYC", self.intern({**self.KYC, "Broker/cointracking.csv": HCT + row}))

    def test_nokyc_account_without_bitcoin_gives_no_hint(self):
        monero = self.buy("Bisq", b="1", bc="XMR")
        self.assertEqual("", self.intern({"Broker/cointracking.csv": HCT + self.buy("Kraken") + monero}))

    # ── Ledger: auch nur gezählte Zeilen (r4a-6) ──

    def test_uncounted_rows_of_a_nokyc_ledger_account_stop(self):
        row = "2024-05-01T10:00:00.000Z,{st},{c},{t},0.07,0.0001,h{n},{name},xpub{n},EUR,0,0\n"
        kyc = row.format(st="Confirmed", c="BTC", t="IN", n=1, name="Bitcoin 1")
        for st, c, t in (("Pending", "BTC", "IN"), ("Confirmed", "BTC", "NONE"), ("Confirmed", "XBT", "IN")):
            self.stops({**self.KYC, "wallets/l.csv": HLE + kyc + row.format(st=st, c=c, t=t, n=2, name="noKYC")}, "Das Konto „noKYC“")

    # ── Ja/Nein-Spalte ──

    def test_dash_counts_as_empty(self):
        row = "2024-06-15,0.01,600.00,privat,{},\n"
        for dash in ("-", "–"):
            self.assertEqual(reports({**self.KYC, "manual_sales.csv": HMS + row.format(dash)}).keys(),
                             reports({**self.KYC, "manual_sales.csv": HMS + row.format("")}).keys())
        self.stops({**self.KYC, "manual_sales.csv": HMS + "2024-06-15,0.01,600.00,noKYC,-,\n"}, "leer oder fehlt")

    # ── Lücken aus der Mutationsprobe (r4b-12) ──

    def test_nokyc_time_still_follows_a_kyc_source(self):
        electrum = ("transaction_hash,label,confirmations,value,fiat_value,fee,fiat_fee,timestamp\n"
                    "ab01,,100,0.01,,,,2024-10-26 10:00\nab02,,100,-0.0051,,0.0001,,2024-10-27 02:30\n")
        def times(extra):
            with tempfile.TemporaryDirectory() as tmp:
                for name, text in {**self.KYC, "wallets/nokyc/el.csv": electrum, **extra}.items():
                    f = Path(tmp) / name
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(text, encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    return [t.date for t in main.load_all_transactions(Path(tmp)) if t.source.startswith("electrum:")]
        other = HBB + "2024-10-27T01:30:00+00:00,received,500000,satoshi,0,satoshi,bc1qx,ab02,\n"
        self.assertNotEqual(times({}), times({"bitbox/kyc.csv": other}))

    def test_pots_without_custody_are_kept_per_class(self):
        """Ein noKYC-Direktkauf macht den gleichnamigen KYC-Topf nicht zu einem ohne Verwahrort (r3a-7)."""
        from src.fifo_engine import FifoEngine
        from src.models import ANY_WALLET, Transaction, TxType
        def tx(typ, day, btc, eur, **kw):
            return Transaction(**{"type": typ, "date": datetime(2024, 1, day, tzinfo=timezone.utc), "btc_amount": D(btc), "eur_amount": D(eur),
                                  "eur_price_per_btc": D("0"), "fee_eur": D("0"), "source": "x", "wallet": "x", "tx_id": f"{typ}{day}", "note": "", **kw})
        kyc = [tx(TxType.BUY, 1, "1", "100"), tx(TxType.SELL, 5, "0.5", "80", source="manual", wallet=ANY_WALLET, direct=True)]
        def left(txs):
            engine = FifoEngine()
            engine.process(txs)
            return [(l.btc_amount, l.no_kyc) for l in engine.remaining_lots() if not l.no_kyc]
        self.assertEqual(left(kyc), left(kyc + [tx(TxType.BUY, 2, "1", "100", no_kyc=True, direct=True)]))


class RoundTwoRobustnessTest(unittest.TestCase):
    """r2c-1, r2c-3, r2c-10, r2c-12."""

    def test_way_is_shared_between_parts(self):
        """Als flache Liste kopierte jedes Teil-Lot den ganzen Weg: 2.000 Umbuchungen brauchten 4,5 GB."""
        import tracemalloc
        from src.fifo_engine import FifoEngine
        from src.models import Transaction, TxType
        from src.wallet_report import way
        start = datetime(2023, 1, 1, tzinfo=timezone.utc)
        txs = [Transaction(type=TxType.BUY, date=start + timedelta(minutes=i), btc_amount=D("1"), eur_amount=D("100"),
                           eur_price_per_btc=D("100"), fee_eur=D("0"), fee_btc=D("0"), source="a", tx_id=f"b{i}", note="")
               for i in range(10)]
        for i in range(600):
            src, dst = ("a", "b") if i % 2 == 0 else ("b", "a")
            for kind, wallet, sec in ((TxType.TRANSFER_OUT, src, 0), (TxType.TRANSFER_IN, dst, 30)):
                txs.append(Transaction(type=kind, date=start + timedelta(days=1, minutes=i, seconds=sec),
                                       btc_amount=D("9.5") if i % 2 == 0 else D("9.4"), eur_amount=D("0"), eur_price_per_btc=D("0"),
                                       fee_eur=D("0"), fee_btc=D("0"), source=wallet, tx_id=f"t{i}", note=""))
        tracemalloc.start()
        engine = FifoEngine()
        engine.process(txs)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        lots = engine.remaining_lots()
        self.assertEqual(sum(l.btc_amount for l in lots), D("10"))
        self.assertGreater(max(len(list(way(l.path))) for l in lots), 500)
        self.assertLess(peak, 12_000_000)

    def test_rate_problem_does_not_blame_the_private_file(self):
        row = '"Trade","0.01","BTC","500.00","USD","","","Konto","","","06.03.2024 12:00:00",""\n'
        for files in ({"fx_cache.json": "{"}, {}):
            text = row if files else row.replace("2024", "2099")
            with self.assertRaises(parsers.PrivateError) as cm:
                fx_rates._cache = None
                reports({"Broker/cointracking_nokyc.csv": HCT + text, **files})
            self.assertNotIn("beschädigt?", str(cm.exception))
            self.assertRegex(str(cm.exception), "^(fx_cache.json|Wechselkurs|.*Kurstabelle)")

    def test_fx_cache_with_bom_and_unreadable(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fx_cache.json"
            with mock.patch.object(fx_rates, "CACHE_FILE", path), mock.patch.object(fx_rates, "_cache", {}):
                path.write_text('{"2023-01-10:CHF": 1.01}', encoding="utf-8-sig")
                fx_rates._load_cache()
                self.assertEqual(fx_rates._cache, {"2023-01-10:CHF": D("1.01")})
                path.unlink()
                path.mkdir()
                with self.assertRaisesRegex(RuntimeError, "fx_cache.json: nicht lesbar"):
                    fx_rates._load_cache()


class NoKycNameTest(unittest.TestCase):
    """a-4: übliche Schreibweisen von „nokyc“ im Dateinamen."""

    def test_spellings(self):
        from src.parsers import is_nokyc_name
        for name in ("ct_nokyc.csv", "meinnoKYC.csv", "ct_no-kyc.csv", "NO_KYC.csv", "no kyc 2024.csv", "non-kyc.csv",
                     "ohne KYC.csv", "kein_kyc.csv", "without-kyc.csv", "blockpit.no.kyc.csv"):
            self.assertTrue(is_nokyc_name(name), name)
        for name in ("no–kyc.csv", "no+kyc.csv", "no%20kyc.csv", "no(kyc).csv", "nicht-kyc.csv", "not KYC.csv", "keine_KYC.csv",
                     "KYC-frei.csv", "kycfree.csv", "kyc_nein_2024.csv", "no\u00adkyc.csv", "no\u200bkyc.csv"):      # r2a-8
            self.assertTrue(is_nokyc_name(name), name)
        for name in ("cointracking.csv", "kyc.csv", "casino-kyc.csv", "Vulkano KYC.csv", "kraken_kyc.csv", "",
                     "kyc_freigabe.csv", "kyc-freiburg.csv", "kyc no 2.csv", "Notar KYC.csv"):
            self.assertFalse(is_nokyc_name(name), name)

    def test_account_stays_out_of_official_documents(self):
        row = '"Trade","0.02","BTC","1000.00","EUR","","","Zweitkonto","","","05.03.2024 12:00:00",""\n'
        docs = reports({**FxSourceTest.KYC, "Broker/cointracking_no-kyc.csv": HCT + row})
        self.assertEqual(FxSourceTest._official(reports(FxSourceTest.KYC)), FxSourceTest._official(docs))
        self.assertIn("Zweitkonto", docs["nokyc_intern_2024.txt"])


class TaxSummaryTest(unittest.TestCase):
    """b-4, b-6, b-7: Freigrenze und Hinweise."""

    NK = {"manual_buys.csv": HMB + "{y}-02-01,0.01000000,200.00,P2P,,\n",
          "manual_sales.csv": HMS + "{y}-06-02,0.01000000,{e},P2P,ja,\n"}

    def _nokyc(self, year, eur, extra=None):
        files = {n: t.replace("{y}", str(year)).replace("{e}", eur) for n, t in self.NK.items()}
        return reports({**files, **(extra or {})})[f"nokyc_intern_{year}.txt"]

    def test_limit_of_the_year(self):
        self.assertIn("Freigrenze 2023 (600 EUR): ERREICHT", self._nokyc(2023, "850.00"))
        self.assertIn("Freigrenze 2024 (1,000 EUR): NICHT ERREICHT", self._nokyc(2024, "850.00"))

    def test_kyc_fee_counts_for_the_common_limit(self):
        # KYC-Gebühr 0,01 BTC aus einem jungen Kauf: Gewinn daraus zählt in die gemeinsame Summe
        kyc = {"Broker/21bitcoin-gesamt.csv": H21 + "1,21bitcoin,Depot,01.02.2024 10:00:00,BTC,0.02000000,EUR,200.00,EUR,0.00,trade,,\n"
               + "2,21bitcoin,Depot,01.06.2024 10:00:00,,,BTC,0.01000000,BTC,0.01000000,withdrawal,,\n",
               "bitbox/a.csv": HBB + "2024-06-01T12:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n"}
        self.assertIn("NICHT ERREICHT", self._nokyc(2024, "750.00"))
        text = self._nokyc(2024, "750.00", kyc)
        self.assertIn("Freigrenze 2024 (1,000 EUR): ERREICHT", text)

    def test_fee_without_purchase_is_flagged(self):
        fee = {"bitbox/nokyc/a.csv": HBB + "2024-01-05T12:20:00+01:00,sent_to_yourself,100000,satoshi,50000,satoshi,bc1qx,aa01,\n"}
        self.assertIn("ACHTUNG: Summen unvollständig", self._nokyc(2024, "210.00", fee))
        self.assertNotIn("ACHTUNG: Summen unvollständig", self._nokyc(2024, "210.00"))
        kyc = {"bitbox/a.csv": HBB + "2024-01-05T12:20:00+01:00,sent_to_yourself,100000,satoshi,50000,satoshi,bc1qx,aa01,\n"}
        self.assertIn("ACHTUNG: 0.00050000 BTC ohne Anschaffungs-Zuordnung", reports(kyc)["steuerreport_2024.txt"])

    def test_sale_without_purchase_is_flagged(self):
        text = reports({"manual_sales.csv": HMS + "2024-06-02,0.01000000,650.00,P2P,ja,\n"})["nokyc_intern_2024.txt"]
        self.assertIn("ACHTUNG: Summen unvollständig", text)

    def test_loss_names_the_tax_form(self):
        files = {"Broker/Bison-CSV-Gesamt.csv": HBI + "B1; Buy; ; Btc; 600.00; 0.01000000; 60000.00; 0; 2024-03-01 10:00:00\n"
                 "S1; Sell; ; Btc; 500.00; 0.01000000; 50000.00; 0; 2024-06-01 10:00:00\n"}
        self.assertIn("Ergebnis ist ein Verlust: in der Anlage SO angeben", reports(files)["steuerreport_2024.txt"])


class CliMessageTest(unittest.TestCase):
    """b-5, c-8: gewollte Abbrüche als Meldung, nicht als Traceback."""

    def _cli(self, files):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            root = Path(__file__).resolve().parent.parent
            return subprocess.run([sys.executable, str(root / "src" / "main.py"), "--all", "--data-dir", tmp],
                                  capture_output=True, text=True, cwd=root)

    def test_log_only_is_printed(self):
        row = "{d},Confirmed,{c},IN,{a},0.00001,{h},{c} 1,xpub{c},EUR,100,100\n"
        res = self._cli({"wallets/ledger.csv": HLE
                         + row.format(d="2024-05-01T10:00:00.000Z", c="BTC", a="0.01", h="ab01")
                         + row.format(d="2024-05-02T10:00:00.000Z", c="ETH", a="1.5", h="ab02")})
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("anderer Kryptowährungen übersprungen", res.stdout)

    def test_nokyc_name_in_a_kyc_folder_stops(self):
        """r2a-3: Die Wallet stünde sonst im Steuerreport."""
        row = "2024-05-01T12:20:00+02:00,received,1000000,satoshi,,,bc1qx,aa01,\n"
        for name in ("bitbox/kasse_nokyc.csv", "bitbox/no-kyc.csv", "wallets/kasse_ohne-kyc.csv"):
            text = HBB + row if name.startswith("bitbox") else HSP + "2024-05-01 10:00:00,,0.01,0.01,,aa01\n"
            res = self._cli({name: text})
            self.assertEqual(res.returncode, 2, name)
            self.assertIn(f"{name}: Der Name sagt noKYC", res.stderr)
        self.assertEqual(self._cli({"bitbox/nokyc/kasse_nokyc.csv": HBB + row}).returncode, 0)
        self.assertEqual(self._cli({"bitbox/nokyc/kasse_nokyc.csv": HBB + row, "wallets/._kasse_nokyc.csv": "x"}).returncode, 0)   # r3b-9
        # Börsen, deren Exporte immer als KYC zählen (r3a-1)
        res = self._cli({"Broker/21bitcoin_nokyc.csv": H21 + "1,21bitcoin,Depot,10.01.2023 10:00:00,BTC,0.02,EUR,700.00,EUR,0.00,trade,,\n"})
        self.assertEqual(res.returncode, 2)
        self.assertIn("Broker/21bitcoin_nokyc.csv: Der Name sagt noKYC", res.stderr)

    def test_rate_after_the_table(self):
        res = self._cli({"Broker/Pocket_2099.csv": HPO
                         + "exchange,2099-01-10T10:00:00.000Z,BTC,0.01000000,CHF,200.00,CHF,0,20000.00\n"})
        self.assertEqual(res.returncode, 2)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("bis zum 31.12.", res.stderr)

    def test_broken_fx_cache_is_named(self):
        pocket = HPO + "exchange,2023-01-10T10:00:00.000Z,BTC,0.01000000,CHF,200.00,CHF,0,20000.00\n"
        for text in ("", "{", '{"2023-01-10:CHF": "1,01"}'):
            res = self._cli({"Broker/Pocket_2023.csv": pocket, "fx_cache.json": text})
            self.assertEqual(res.returncode, 2, text)
            self.assertNotIn("Traceback", res.stderr)
            self.assertIn("fx_cache.json", res.stderr)
            self.assertNotIn("Pocket_2023.csv", res.stderr)



class HermesTest(unittest.TestCase):
    """Gegenprobe vom 31.12.2026 (Kimi K3, GLM 5.3)."""
    HLN = HLE.replace(",Account xpub", "")
    LED = "{d}T10:00:00.000Z,Confirmed,BTC,{t},{a},0.0001,{h},Bitcoin 1{x},EUR,0,0\n"
    HINT = "in einem Export mit und in einem ohne"

    def led(self, d, t, a, h, x=""):
        return self.LED.format(d=d, t=t, a=a, h=h, x=x)

    def test_more_platforms_without_kyc(self):
        for name in ("RetoSwap", "Reto Swap", "haveno-reto", "Mostro P2P", "Vexl"):
            self.assertTrue(parsers.is_nokyc_account(name), name)
        # Paxful verlangte KYC
        for name in ("Reto Mueller", "Kraken Swap", "Paxful", "Familie Vexler", "Mostrowski", "SafeHavenOne", "CuxhavenOst"):
            self.assertFalse(parsers.is_nokyc_account(name), name)

    def test_ledger_account_with_and_without_xpub(self):
        old = self.HLN + self.led("2024-02-01", "IN", "0.05", "h1")
        new = HLE + self.led("2024-03-01", "IN", "0.03", "h2", ",xpub1") + self.led("2024-06-01", "OUT", "0.06", "h3", ",xpub1")
        docs = {n: " ".join(t.split()) for n, t in reports({"wallets/alt.csv": old, "wallets/neu.csv": new}).items()}
        self.assertIn(self.HINT, docs["steuerreport_2024.txt"])
        self.assertNotIn("Bitcoin 1", docs["steuerreport_2024.txt"])
        # Gleicher Name in der anderen Klasse ist kein Fall dafür und verrät sich nicht im Steuerreport
        only = " ".join(reports({"wallets/neu.csv": new, "wallets/nokyc/alt.csv": old})["steuerreport_2024.txt"].split())
        self.assertNotIn(self.HINT, only)

    def test_ledger_empty_xpub_column_counts_as_missing(self):
        out = self.led("2024-06-01", "OUT", "0.01", "h{0}", ",")
        files = {f"wallets/{i}.csv": HLE + self.led("2024-02-01", "IN", "0.05", f"g{i}", ",") + out.format(i) for i in (1, 2)}
        self.assertIn("2 Exporte ohne „Account xpub“", " ".join(reports(files)["steuerreport_2024.txt"].split()))
        # Eine Datei nur mit anderen Kryptowährungen zählt nicht mit
        del files["wallets/2.csv"]
        files["wallets/eth.csv"] = self.HLN + self.led("2024-02-01", "IN", "0.05", "e1").replace(",BTC,", ",ETH,")
        self.assertNotIn("Exporte ohne „Account xpub“", " ".join(reports(files)["steuerreport_2024.txt"].split()))

    def test_renamed_account_with_a_twin(self):
        """Umbenanntes Konto, während ein anderes Konto denselben Vorgang enthält: Abbruch. Gesamtdatei plus je Konto eine: keiner."""
        buy = RoundFourTest().buy
        for twin in ("Bisq", "Kraken"):
            with self.assertRaisesRegex(Exception, "umbenannt"):
                reports({"Broker/cointracking_a.csv": HCT + buy("Kasse") + buy(twin),
                         "Broker/cointracking_b.csv": HCT + buy("Kasse noKYC") + buy(twin)})
        reports({"Broker/cointracking_a.csv": HCT + buy("Kraken") + buy("Bisq"), "Broker/cointracking_b.csv": HCT + buy("Kraken"),
                 "Broker/cointracking_c.csv": HCT + buy("Bisq")})


if __name__ == "__main__":
    unittest.main()
