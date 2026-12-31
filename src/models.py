from __future__ import annotations
from dataclasses import dataclass, field
from decimal import Decimal
from datetime import date, datetime
from enum import Enum
from zoneinfo import ZoneInfo

# Deutsche Zeitzone — maßgeblich für Steuerjahr und Haltefrist ist das
# Kalenderdatum in deutscher Zeit, nicht UTC (ein Verkauf am 31.12. um 23:30 UTC
# gehört steuerlich schon ins Folgejahr).
TZ_DE = ZoneInfo("Europe/Berlin")


def de_date(dt: datetime) -> date:
    """Kalenderdatum in deutscher Zeit — für Steuerjahr, Haltefrist und Anzeige."""
    return dt.astimezone(TZ_DE).date()


class TxType(Enum):
    BUY          = "buy"           # BTC-Kauf bei Broker (EUR → BTC)
    SELL         = "sell"          # BTC-Verkauf bei Broker (BTC → EUR)
    TRANSFER_OUT = "transfer_out"  # BTC von Broker/Wallet weggeschickt (eigene Wallet)
    TRANSFER_IN  = "transfer_in"   # BTC auf Broker/Wallet empfangen (eigene Wallet)
    # Unentgeltliche Übertragung an Dritte (Schenkung/Spende): keine Veräußerung
    # i.S.d. § 23 EStG (keine entgeltliche Übertragung, BMF 06.03.2025 Rn. 54),
    # aber ein Bestandsabgang — die FiFo-Lots verlassen den Pool ohne Gewinn.
    GIFT_OUT     = "gift_out"


class DisposalKind(Enum):
    """Warum ein FiFo-Lot (teilweise) verbraucht wurde."""
    SELL = "sell"   # Verkauf gegen EUR
    FEE  = "fee"    # in BTC entrichtete Gebühr (Netzwerk-/Auszahlungsgebühr):
                    # Tausch gegen Dienstleistung = Veräußerung (BMF 06.03.2025 Rn. 33, 54, 60)
    GIFT = "gift"   # unentgeltliche Übertragung: kein Veräußerungsgeschäft, nur Bestandsabgang


# Pseudo-Wallets der walletbezogenen FiFo-Rechnung (BMF 06.03.2025 Rn. 62).
# ANY_WALLET: Verkauf ohne bekannte Wallet (manual_sales ohne Spalte `wallet`) —
#   die Engine rechnet ihn walletübergreifend innerhalb seiner Klasse, mit Warnung.
# EXTERN_WALLET: Ziel eines Abgangs, zu dem kein Eingang in einer eingelesenen
#   Wallet gefunden wurde — die Lots bleiben erhalten, sind aber nicht mehr greifbar.
ANY_WALLET = "*"
EXTERN_WALLET = "extern"


# Selbstverwahrte Wallets: Quelle „<art>:<name>“. Der Name stammt aus der Ablage
# des Nutzers (Dateiname, bei Ledger Live der Kontoname) und ist ein privates Label
# (SA-016) — offizielle Dokumente nennen nur die Art („Sparrow-Wallet 1“).
# Reihenfolge = Reihenfolge in Datenquellen-Listen.
WALLET_KINDS = {
    "bitbox": "BitBox",
    "sparrow": "Sparrow",
    "electrum": "Electrum",
    "trezor": "Trezor",
    "ledger": "Ledger",
}


def own_wallet(wallet: str) -> tuple[str, str] | None:
    """(Art, privater Name) einer selbstverwahrten Wallet, sonst None (Broker, extern, manual)."""
    kind, sep, name = wallet.partition(":")
    if sep and kind in WALLET_KINDS:
        return kind, name
    return None


def wallet_name(wallet: str) -> str:
    """Privater Name ohne Art-Präfix (nur interne Kanäle); sonst unverändert."""
    own = own_wallet(wallet)
    return own[1] if own else wallet


def wallet_label(wallet: str):
    """Bezeichnung einer Wallet für Meldungen. Wallet-Namen sind private Labels
    (SA-016) und gehen nur in den internen Kanal — im offiziellen steht ein
    neutraler Platzhalter. Broker-Konten dürfen beim Namen genannt werden."""
    from .parsers import FileRef
    own = own_wallet(wallet)
    if own:
        art = WALLET_KINDS[own[0]]
        return FileRef(f"{art}-Wallet „{own[1]}“", placeholder=f"einer {art}-Wallet")
    return wallet


SATOSHI = Decimal("100000000")


def sat_to_btc(satoshi: int | str) -> Decimal:
    return Decimal(str(satoshi)) / SATOSHI


@dataclass
class Transaction:
    date: datetime          # timezone-aware (UTC; Swissquote/Bisq: Europe/Berlin) — Steuerjahr/Haltefrist via de_date()
    type: TxType
    btc_amount: Decimal     # immer positiv, in BTC
    eur_amount: Decimal     # Kaufpreis oder Verkaufserlös vor Gebühren; 0 bei Transfer
    eur_price_per_btc: Decimal  # 0 bei Transfer
    fee_eur: Decimal        # Gebühren in EUR; 0 wenn nicht bekannt
    source: str             # z.B. "21bitcoin", "bison", "bitbox:wallet1", "sparrow:cold" (WALLET_KINDS)
    tx_id: str
    note: str
    no_kyc: bool = False    # True = P2P-Kauf (Bisq/Robosats/manual) — nicht im Finanzamt-Report
    # In BTC entrichtete Gebühr (Miner-Fee bei Wallet-Transfers, Auszahlungsgebühr
    # des Brokers in BTC, Bisq-Handelsgebühr). Sie verlässt den Bestand ZUSÄTZLICH
    # zu btc_amount und wird von der FiFo-Engine als eigene Veräußerung des
    # Gebührenanteils zum Tageskurs verbucht (H8). 0 = keine oder unbekannt.
    fee_btc: Decimal = Decimal("0")
    # Wallet, in der der Vorgang stattfindet (FiFo-Topf, BMF Rn. 62). Leer → die
    # Quelle selbst: das Broker-Konto bzw. `bitbox:{name}`. manual_* setzen sie
    # aus der Spalte `wallet`, manual_sales ohne Spalte → ANY_WALLET.
    wallet: str = ""
    # Handel direkt mit der eigenen Wallet, ohne Bestand beim Anbieter: der
    # Kauf liefert an eine eigene Wallet (Pocket, Bisq, manual_buys), der Verkauf
    # wird aus einer eigenen Wallet bedient (Pocket, manual_sales). Die
    # Übertrags-Zuordnung verbindet solche Vorgänge mit dem passenden
    # Eingang bzw. Abgang (transfer_matching).
    direct: bool = False
    # Woher der Wechselkurs dieses Vorgangs stammt: "ezb" (Tabelle), "manuell"
    # (fx_cache.json), leer = in EUR gebucht. Je Vorgang, nie je Lauf: der Nachweis
    # nennt die Kursquelle nur für seine eigenen Vorgänge — ein Merker über den ganzen
    # Lauf verriet einen noKYC-Kauf in USD/CHF (Audit v1.7, a-1).
    fx: frozenset = frozenset()

    _DECIMAL_FIELDS = ("btc_amount", "eur_amount", "eur_price_per_btc", "fee_eur", "fee_btc")

    def __post_init__(self):
        if not self.wallet:
            self.wallet = self.source
        # Sicherstellen dass alle Decimal-Felder auch Decimal sind
        for f in self._DECIMAL_FIELDS:
            val = getattr(self, f)
            if not isinstance(val, Decimal):
                object.__setattr__(self, f, Decimal(str(val)))
        # Negative Beträge hart ablehnen — ein Vorzeichen-Tippfehler (z.B. in
        # manual_buys.csv) würde sonst die FiFo-Kette lautlos korrumpieren
        # Infinity und NaN passieren jeden Vorzeichentest (Infinity < 0 ist False)
        # und würden die FiFo-Kette verseuchen, statt laut zu scheitern (H9).
        for f in self._DECIMAL_FIELDS:
            val = getattr(self, f)
            if not val.is_finite():
                raise ValueError(
                    f"{self.source}: unendlicher oder undefinierter Wert bei {f} "
                    f"({val}) — bitte den Betrag in der CSV korrigieren."
                )
        # Auch Überträge (A4, Audit 03.10.2026): ein negativer Eingang/Abgang
        # kippte die FiFo-Reihenfolge und damit die Haltefrist — ohne Meldung.
        if self.btc_amount < 0:
            raise ValueError(
                f"{self.source} {de_date(self.date)}: negative Menge {self.btc_amount} BTC bei "
                f"{self.type.value} — Beträge immer positiv angeben."
            )
        if self.type in (TxType.BUY, TxType.SELL):
            if self.btc_amount < 0 or self.eur_amount < 0 or self.fee_eur < 0:
                raise ValueError(
                    f"{self.source} {de_date(self.date)}: negativer Betrag bei {self.type.value} "
                    f"(btc={self.btc_amount}, eur={self.eur_amount}, fee={self.fee_eur}) — "
                    f"Beträge immer positiv angeben."
                )
        # Eine negative Gebühr würde in der Engine Bestand ERZEUGEN statt verbrauchen.
        if self.fee_btc < 0:
            raise ValueError(
                f"{self.source} {de_date(self.date)}: negative Gebühr fee_btc={self.fee_btc} — "
                f"Beträge immer positiv angeben."
            )


@dataclass
class Lot:
    """Ein FiFo-Lot: ein Kauf mit verbleibender BTC-Menge und Einstandspreis."""
    purchase_date: datetime
    btc_amount: Decimal     # verbleibende BTC in diesem Lot
    cost_per_btc: Decimal   # (eur_amount + fee_eur) / original_btc_amount
    source: str
    tx_id: str
    no_kyc: bool = False
    wallet: str = ""        # Wallet, in der das Lot gerade liegt (wandert mit Überträgen)
    # Nummern der Umbuchungen, über die das Lot gewandert ist (engine.move_no); Teil-Lots
    # erben den Weg. Der Nachweis liest ihn hier ab, statt ihn über Zeitstempel zu
    # suchen: manual_* kennt nur den Tag, die Engine bucht dann anders (Audit v1.7, b-1).
    # Verkettet als (Weg davor, Nummer), damit Teil-Lots ihn teilen: als flache Liste kopierte jedes
    # ihn ganz, 2.000 Umbuchungen brauchten 4,5 GB (r2c-1). Lesen mit `way`, nie vergleichen oder ausgeben.
    path: tuple = field(default=(), compare=False, repr=False)
    fx: frozenset = frozenset()   # Kursquelle des Kaufs (Transaction.fx)


@dataclass
class DisposalMatch:
    """Ergebnis der FiFo-Zuordnung bei einem Verkauf."""
    lot_purchase_date: datetime
    lot_source: str
    btc_used: Decimal
    cost_per_btc: Decimal       # Einstandspreis
    net_sell_price_per_btc: Decimal  # Netto-Verkaufspreis (nach Gebühren)
    gain_eur: Decimal           # positiv = Gewinn, negativ = Verlust
    holding_days: int
    is_tax_free: bool           # Haltedauer > 365 Tage
    lot_wallet: str = ""        # Wallet, aus der das Lot verbraucht wurde
    lot_path: tuple = field(default=(), compare=False, repr=False)   # Lot.path des verbrauchten Lots
    lot_fx: frozenset = frozenset()   # Kursquelle seines Kaufs


@dataclass
class SellResult:
    """Komplettes Ergebnis eines Bestandsabgangs nach FiFo-Auflösung.

    Der Name stammt aus der Zeit, als nur Verkäufe Lots verbrauchten. Seit H8
    gilt dasselbe für in BTC entrichtete Gebühren (kind=FEE, Veräußerung des
    Gebührenanteils) und für unentgeltliche Übertragungen (kind=GIFT, kein
    Veräußerungsgeschäft, gain_eur je Match = 0). Reports lesen Menge, Erlös und
    Kurs über die Properties unten — nicht direkt aus sell_tx, denn bei einer
    Gebühr ist die abgegangene Menge sell_tx.fee_btc, nicht sell_tx.btc_amount.
    """
    sell_tx: Transaction
    matches: list[DisposalMatch] = field(default_factory=list)
    # Restmenge, der KEIN Anschaffungsgeschäft zugeordnet werden konnte (FiFo-Pool
    # lief mitten im Verkauf leer). > 0 heißt: für diesen Teil existiert weder
    # Anschaffungsdatum noch Einstandspreis — Haltedauer also unbekannt.
    unmatched_btc: Decimal = Decimal("0")
    kind: DisposalKind = DisposalKind.SELL
    # Nur bei kind=FEE: Tageskurs, zu dem der Gebührenanteil bewertet wurde.
    # None = kein Kurs verfügbar (Kurstabelle endet vor dem Datum) — dann ist der
    # Bestandsabgang gebucht, Erlös und Gewinn aber NICHT ermittelt.
    fee_price_per_btc: Decimal | None = None

    @property
    def disposed_btc(self) -> Decimal:
        """Menge, die den Bestand verlassen hat (bei Gebühren: die Gebühr selbst)."""
        return self.sell_tx.fee_btc if self.kind == DisposalKind.FEE else self.sell_tx.btc_amount

    @property
    def is_priced(self) -> bool:
        """False nur bei einer Gebühr ohne Kurs — Gewinn/Verlust dann nicht ermittelt."""
        return self.kind != DisposalKind.FEE or self.fee_price_per_btc is not None

    @property
    def price_per_btc(self) -> Decimal:
        """Kurs, zu dem der Abgang bewertet ist (0 = unentgeltlich oder unbekannt)."""
        if self.kind == DisposalKind.SELL:
            return self.sell_tx.eur_price_per_btc
        if self.kind == DisposalKind.FEE and self.fee_price_per_btc is not None:
            return self.fee_price_per_btc
        return Decimal("0")

    @property
    def proceeds_eur(self) -> Decimal:
        """Veräußerungserlös vor Gebühren (Verkauf) bzw. Wert des Gebührenanteils.
        0 bei unentgeltlicher Übertragung und bei Gebühr ohne Kurs."""
        if self.kind == DisposalKind.SELL:
            return self.sell_tx.eur_amount
        if self.kind == DisposalKind.FEE and self.fee_price_per_btc is not None:
            return self.sell_tx.fee_btc * self.fee_price_per_btc
        return Decimal("0")

    @property
    def proceeds_tax_free_eur(self) -> Decimal:
        """Teil von proceeds_eur, der auf Einheiten nach Ablauf der Jahresfrist entfällt
        (vor Gebühren; Anlage SO ab 2026, „Veräußerungen außerhalb der Veräußerungsfrist“).
        Mengen ohne Anschaffungsdaten zählen nicht mit, ihre Haltedauer ist unbekannt."""
        free = sum((m.btc_used for m in self.matches if m.is_tax_free), start=Decimal("0"))
        if not free or not self.disposed_btc:
            return Decimal("0")
        if free == self.disposed_btc:
            return self.proceeds_eur
        return self.proceeds_eur * free / self.disposed_btc

    @property
    def is_fully_covered(self) -> bool:
        """True nur, wenn die GESAMTE veräußerte Menge FiFo-Lots zugeordnet wurde.

        Ein Leere-Test auf matches reicht nicht: läuft der Pool mitten im Verkauf
        leer, ist matches nicht leer, aber zu kurz — und all(m.is_tax_free) über
        die vorhandenen Lots würde eine Steuerfreiheit bescheinigen, die für die
        fehlende Menge nie berechnet wurde.
        """
        return bool(self.matches) and self.unmatched_btc <= Decimal("0")

    @property
    def total_btc_matched(self) -> Decimal:
        return sum((m.btc_used for m in self.matches), start=Decimal("0"))

    # start=Decimal("0") ist Pflicht: ohne ihn liefert sum() bei leerer
    # matches-Liste den int 0, und _r()/quantize() in tax_report.py stirbt
    # dann mit AttributeError (unzugeordneter Verkauf → kein Report).
    @property
    def total_gain_taxable(self) -> Decimal:
        return sum((m.gain_eur for m in self.matches if not m.is_tax_free), start=Decimal("0"))

    @property
    def total_gain_tax_free(self) -> Decimal:
        return sum((m.gain_eur for m in self.matches if m.is_tax_free), start=Decimal("0"))

    @property
    def total_gain(self) -> Decimal:
        return sum((m.gain_eur for m in self.matches), start=Decimal("0"))
