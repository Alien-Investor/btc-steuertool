# Datenformate und Report-Beispiel — BTC Steuertool

Ausgelagert aus `CLAUDE.md` (02.10.2026, Wortlaut unverändert). Vor jeder Arbeit an `src/parsers/` oder an einem neuen Parser lesen.

## Datenquellen

**Leseregeln für alle Parser (seit dem Parser-Audit 03.10.2026, `src/parsers/__init__.py`):** Jeder Parser liest über
`read_rows(...)` mit einer Liste von Pflichtspalten. Fehlt eine, bricht der Lauf hart ab (Datei + Spalte); eine BOM am
Dateianfang wird abgestreift, Schlüssel und Werte getrimmt, Zeilen mit falscher Feldanzahl und Zeilenumbrüche innerhalb
eines Feldes (nicht geschlossenes Anführungszeichen) sind harte Fehler mit Zeilennummer. Zahlen gehen durch `parse_amount`
(Punkt als Dezimaltrenner; ein Komma nur, wenn eindeutig; `-` und leer = 0; NaN/Infinity/≥ 1e15 abgelehnt), ISO-Zeitstempel
durch `parse_iso_datetime` (Zeitzone Pflicht, `Z` erlaubt). Warnungen sind auf 1.000 je Lauf gedeckelt. **Neue Parser
nutzen genau diese Helfer** — `row.get("Spalte", "")` ohne Pflichtspaltenprüfung ist der Fehler, den das Audit gefunden hat.

### BitBox-Wallets (`bitbox/`)
Eine oder mehrere eigene Wallets, alle im gleichen Format (CSV, Komma-getrennt, UTF-8):

```
Time,Type,Amount,Unit,Fee,Fee Unit,Address,Transaction ID,Note
```

- `Amount` und `Fee` in **Satoshi** (1 BTC = 100.000.000 Satoshi) → immer in BTC umrechnen
- `Type`: `sent` oder `received`
- `Time`: ISO 8601 mit Timezone-Offset, z.B. `2025-10-10T13:10:52+02:00`
- `Note`-Feld ist beschreibend (z.B. "Übertrag an Wallet 2", "Verkauf an Börse Bison")
- Dateien: beliebige Namen möglich, z.B. `wallet1.csv`, `wallet2.csv` — alle `*.csv` im `bitbox/`-Ordner werden eingelesen

### Weitere Wallet-Software: Sparrow, Electrum, Trezor Suite, Ledger Wallet/Live (`wallets/`, `wallets/nokyc/`) — seit v1.4

Einstieg `src/parsers/wallet_export.py` (Erkennung an der Kopfzeile, gemeinsame Netto-Logik), je Programm
`wallet_sparrow.py`, `wallet_electrum.py`, `wallet_trezor.py`, `wallet_ledger.py`. **Aus dem Quellcode der Programme
abgeleitet (Versionen über die Git-Historie, Stand 10/2026), noch nicht an einem echten Export bestätigt** — jede Datei
erzeugt eine sichtbare Warnung im Steuerreport (Dateiname im offiziellen Kanal redigiert). BittyTax kennt weder Sparrow
noch Electrum ab 4.6; es diente nur als Zweitquelle. Kein fremder Code.

- **Wallet = Datei** (Quelle `sparrow:<Dateiname>`, `electrum:…`, `trezor:…` — bei Trezor ohne den Zeitstempel `_JJJJMMTTTHHMMSS`,
  den die Suite an den vorgeschlagenen Namen hängt), bei Ledger **Wallet = Konto**
  (`ledger:<Account Name>`, gleiche Namen mit verschiedenem xpub → „Bitcoin 1 (2)“; der xpub geht in kein Dokument).
  Offizielle Dokumente nennen nur die Art: „Sparrow-Wallet“, bei mehreren „Sparrow-Wallet 1“, … (nur KYC gezählt,
  `wallet_report.official_labels`), „Datenquellen“ nennt die Anzahl je Programm. Spalte `wallet` in manual_*.csv und
  `transfer_zuordnung.csv`: Dateiname ohne `.csv` (Ledger: Kontoname); heißen zwei Wallets verschiedener Programme gleich,
  mit Präfix schreiben (`sparrow:cold`).
- **noKYC:** Ordner `wallets/nokyc/` (GUI: „… (noKYC)“ bzw. `nokyc` im Dateinamen). Bei Ledger gilt die Einstufung für alle
  Konten der Datei — KYC- und noKYC-Konten getrennt exportieren.
- **Netto-Formate (Sparrow, Electrum, Ledger):** der Betrag ist die Netto-Änderung der Wallet, bei Ausgängen **inklusive**
  Gebühr → `btc_amount = |Betrag| − Gebühr`, `fee_btc = Gebühr`; `|Betrag| = Gebühr` → an sich selbst (Menge 0, nur Gebühr,
  wie BitBox `sent_to_yourself`). Gebühr leer/0 bei einem Ausgang (fremde Inputs: CoinJoin/Payjoin) → ganzer Betrag als
  Übertrag, laute Warnung „ohne bekannte Gebühr“. Eingänge: eine eingetragene Gebühr gehört dem Absender → ignoriert.
  Schenkungswort im Label → GIFT_OUT (`bitbox.is_gift_note`).

```
Sparrow   ab 2.5.5     Date (UTC),Label,Value (BTC|sats),Balance (…),Fee (…)[,Value (EUR)],Txid
          1.8.6–2.5.4  Date (UTC),Label,Value,Balance,Fee[,Value (EUR)],Txid
          1.8.1–1.8.5  Date,Label,Value,Balance,Fee[,Value (EUR)],Txid            (Ortszeit ohne Zeitzone)
          1.7.2–1.8.0  ohne Fiat-Spalte;  1.5.1–1.7.1  Date,Label,Value,Balance,Txid (ohne Gebühr)
          älter        ohne Txid — nicht unterstützt
Electrum  ab 4.8       oc_transaction_hash,ln_payment_hash,label,confirmations,amount_chain_bc,amount_lightning_bc,
                       fiat_value,network_fee_bc,fiat_fee,timestamp
          4.6–4.7      … network_fee_satoshi …                                     (Gebühr in Satoshi)
          3.3–4.5      transaction_hash,label,confirmations,value,fiat_value,fee,fiat_fee,timestamp
          älter        transaction_hash,label,[confirmations,]value,timestamp       (ohne Gebühr)
Trezor    Timestamp,Date,Time,Type,Transaction ID,Fee,Fee unit,Address,Label,Amount,Amount unit,Fiat (<Basiswährung>),Other
          (Komma ab Suite 25.9.1, davor Semikolon)
Ledger    Operation Date,Status,Currency Ticker,Operation Type,Operation Amount,Operation Fees,Operation Hash,
          Account Name,Account xpub,Countervalue Ticker,Countervalue at Operation Date,Countervalue at CSV Export
          (älter: ohne Status, ohne Countervalue-Spalten, „Account id“ statt „Account xpub“)
```

- **Sparrow:** Einheit BTC (immer 8 Nachkommastellen) oder sats (Ganzzahl) — Einstellung bzw. „Auto“ (BTC, sobald die Wallet
  je einen Output ≥ 1 BTC hatte); ohne Einheit im Kopf (vor 2.5.5) aus der Schreibweise abgeleitet, mit Hinweis. Dezimalkomma
  (Einstellung „Comma“) steht in Anführungszeichen. `Unconfirmed` statt Datum → nicht gebucht, Warnung. Mit Fiat-Spalte folgt
  am Ende eine Kommentarzeile `# Historical …` (übersprungen, `read_rows(comment="#")`).
- **Electrum:** Beträge in BTC mit Punkt, Nullen am Ende abgeschnitten (`1.`, `0.`), unabhängig von der Anzeigeeinheit.
  `timestamp` ist die Ortszeit des Exportrechners **ohne Zeitzone** → als Europe/Berlin gelesen (Hinweis in der Warnung).
  Leerer timestamp (unbestätigt, bis 4.7) → nicht gebucht. Lightning (`ln_payment_hash`, `amount_lightning_bc`) wird nicht
  erfasst, sondern gemeldet; der On-Chain-Teil einer Kanal-Öffnung/-Schließung bleibt als Abgang/Eingang ohne Gegenstück.
- **Trezor Suite:** ein Konto je Datei, **eine Zeile je Output** → Beträge je TX-ID summiert, Gebühr steht nur in der ersten
  Zeile. Amount ohne Vorzeichen, **ohne** Gebühr; `RECV` → Eingang, `SENT` → Abgang + `fee_btc`, `SELF` → nur Gebühr.
  Zeit nur aus `Timestamp` (Unix, UTC) — Date/Time sind nach Sprache und Zeitzone des Rechners formatiert. Formelschutz-`'`
  vor Labels (ab 26.5.2) wird entfernt. Grenzen: CoinJoin/Payjoin (Typ `JOINT`) und unbestätigte TX exportiert die Suite
  nicht, ein aktiver Suchfilter kürzt den Export (Hinweis in der Warnung).
- **Ledger Wallet (bis Desktop 2.131 „Ledger Live“):** alle Konten und Coins in einer Datei, nur `Currency Ticker` BTC zählt (andere → interne Zählwarnung).
  `OUT` = gesendet + Gebühr, `IN` = empfangen (Fees-Spalte = Absendergebühr, ignoriert). Je (Konto, Hash) netto gerechnet:
  Selbstüberweisung im selben Konto (OUT + IN, gleicher Hash) → nur Gebühr. Hash kleingeschrieben. `Status` Failed → übersprungen.
  Konten werden über den Namen zusammengeführt, auch über mehrere Dateien (überlappende Exporte werden so dedupliziert) —
  zwei Ledger-Geräte mit gleich benannten Konten („Bitcoin 1“) in Ledger Wallet vor dem Export umbenennen, sonst gelten sie als eine Wallet.
- **Release-Audit v1.4 (Regeln aus den Funden):** Dedup überlappender Exporte nur innerhalb derselben Wallet (Batch-TX an zwei
  eigene Wallets bleibt erhalten). Gleicher Wallet-Name in KYC und noKYC → Abbruch; gleiche TX-ID zwischen noKYC-Abgang und
  KYC-Eingang → Abbruch (auch bei unbekannter Gebühr). Ledger: gleicher Kontoname mit verschiedenem xpub über zwei Dateien →
  Abbruch; Nummerierung „(2)“ nach xpub sortiert; xpub aus altem „Account id“ gezogen; Status außer Confirmed/Succeeded/leer →
  unbestätigt, nicht gebucht. Trezor: zwei Dateien mit gleichem Namen → Hinweis; SENT an eine Empfangsadresse desselben Kontos →
  Hinweis; Einheit sat/mBTC → Abbruch. Negative Beträge (Trezor, Ledger), fehlende TX-ID/Hash, Beträge über 21 Mio. BTC → Abbruch.
  Electrum `confirmations` 0 → unbestätigt. Doppelte Stunde der Winterzeit (Ortszeit-Formate): gleiche TX-ID mit Zeitzone in einer
  anderen Quelle entscheidet, sonst die aufsteigende Reihenfolge der Datei (`main._resolve_dst`; Grenze: ein rückläufiger
  Blockzeitstempel innerhalb dieser Stunde kann eine Zeile um 1 h verschieben, ohne Folgen für Tag oder Jahr). Ohne Report gibt
  das CLI die Warnungen aus.
- **Runde 2:** noKYC-Sperre über die TX-ID für JEDEN noKYC-Abgang (auch Schenkung, nur Gebühr, schon teilweise verbunden) und bei
  unbekannter Gebühr bzw. noKYC-Direktkauf auch für einen bis 1 % kleineren KYC-Eingang im Zeitfenster. Gleicher Name in KYC und
  noKYC gilt für alle Quellen außer `manual` (auch Sammelimport-Konten). Ledger-Konten werden über ALLE Dateien gemeinsam nach xpub
  nummeriert (`main._number_ledger_accounts`), derselbe xpub unter zwei Namen (umbenannt, alter Export liegt dabei) → Abbruch.
  Leere Spalte zählt wie eine fehlende; gleicher Name mit und ohne xpub → zwei Wallets und Hinweis.
  Dieselbe Wallet doppelt geladen: gleicher Abgang in zwei Wallets → Abbruch, nur gleiche Eingänge und vollständig enthalten →
  Hinweis (`main._check_same_wallet_twice`). Jahre allein mit noKYC-Vorgängen bekommen keine offiziellen Dokumente
  (`report_years(official=True)`). Dateinamen werden als Wallet-Name von Steuer-/Bidi-Zeichen bereinigt.
- Fixtures: `tests/fixtures/{sparrow,sparrow_alt,electrum,electrum_46,electrum_45,trezor,trezor_semikolon,ledger}.csv`
  (eigene Werte), Tests `tests/test_wallet_exporte.py`, GUI `web/test_gui.py` (Erkennung + Rechenlauf gegen CLI).
  Bewusst **nicht** in `examples/`, solange die Formate unbestätigt sind.

### Broker: 21bitcoin (`Broker/21bitcoin*.csv`)
CSV, Komma-getrennt, UTF-8:

```
id,exchange_name,depot_name,transaction_date,buy_asset,buy_amount,sell_asset,sell_amount,
fee_asset,fee_amount,transaction_type,note,linked_transaction
```

- `transaction_date`: Format `DD.MM.YYYY HH:MM:SS`
- Relevante `transaction_type`-Werte:
  - `trade` mit `buy_asset=BTC`: BTC-Kauf — `buy_amount` = BTC, `sell_amount` = EUR, `fee_amount` = EUR
  - `withdrawal` mit `sell_asset=BTC`: BTC-Auszahlung an eigene Wallet — `sell_amount` = BTC, die
    ankommen; `fee_amount` (BTC) kommt OBENDRAUF (15.08.2026 gegen BitBox-`received` geprüft:
    41 von 52 Auszahlungen treffen exakt `sell_amount`, keine `sell_amount − fee`) → `fee_btc`
  - `deposit`: EUR-Einzahlung — irrelevant für Steuer
- EUR-Kaufpreis ist direkt vorhanden (`sell_amount` = EUR bezahlt, `buy_amount` = BTC erhalten)

### Broker: Bison (`Broker/Bison-CSV-Gesamt.csv`)
CSV, Semikolon-getrennt (mit Leerzeichen nach Semikolon), UTF-8:

```
Transaction ID; Transaction type; Currency; Asset; Eur (amount); Asset (amount); Asset (market price); Fee; Date (UTC - Coordinated Universal Time)
```

- `Date`: Format `YYYY-MM-DD HH:MM:SS` (UTC!)
- Relevante Zeilen (nur BTC, ETH ignorieren):
  - `Buy` + `Asset=Btc`: BTC-Kauf — `Eur (amount)` = EUR bezahlt, `Asset (amount)` = BTC erhalten, `Asset (market price)` = EUR/BTC
  - `Sell` + `Asset=Btc`: BTC-Verkauf — `Eur (amount)` = EUR erhalten, `Asset (amount)` = BTC verkauft
  - `Deposit` + `Asset=Btc` (Currency leer): BTC-Eingang von eigener Wallet für Verkauf — Transfer, kein steuerpfl. Vorgang
  - `Withdraw` + `Currency=Eur`: EUR-Auszahlung nach Verkauf — irrelevant
  - `Deposit` + `Currency=Eur`: EUR-Einzahlung — irrelevant
- `Fee` ist immer 0 bei Bison (im Spread enthalten), Preis ist Marktpreis → Gebühr = 0

### Broker: Swissquote (`Broker/Swissquote_CSV-Gesamt.csv`)
CSV, Semikolon-getrennt, **Encoding: Windows-1252** (Umlaute kaputt wenn UTF-8):

```
Datum;Auftrag #;Transaktionen;Symbol;Name;ISIN;Anzahl;Stückpreis;Kosten;
Aufgelaufene Zinsen;Nettobetrag;Saldo;Währung
```

- `Datum`: Format `DD-MM-YYYY HH:MM:SS`
- Relevante `Transaktionen`-Werte:
  - `Kauf`: BTC-Kauf — `Anzahl` = BTC, `Stückpreis` = Preis/BTC, `Kosten` = Gebühr, `Nettobetrag` = Gesamtbetrag (negativ), `Währung` = EUR oder USD
  - `Crypto Withdrawal`: BTC an eigene Wallet — Transfer, kein steuerpfl. Vorgang
  - `Crypto Deposit`: BTC von eigener Wallet — Transfer, kein steuerpfl. Vorgang
- **Wichtig:** `Währung` kann `USD` oder `CHF` sein → historischen EUR-Kurs abrufen!
- Mehrere Kauf-Zeilen mit gleicher `Auftrag #` gehören zu einer Order (summieren)

### Broker: Bisq (`Broker/bisq*.csv`)

CSV, Komma-getrennt, UTF-8 (Bisq-Classic-Export „Portfolio → Verlauf → Als CSV exportieren" bzw. „Portfolio → History →
Export to CSV"; Bisq speichert als `tradeHistory.csv`). Spaltenköpfe und die Werte in `Angebotstyp`/`Status` kommen aus
Bisqs Sprachdatei — der Parser kennt **Deutsch und Englisch** (`bisq.LANGUAGES`, Quelle: Bisq `ClosedTradesView.ColumnNames`
+ `displayStrings.properties` / `displayStrings_de.properties`, Stand 10/2026). Andere Oberflächensprachen → interne Warnung,
keine Transaktion. Der englische Export ist aus dem Quellcode abgeleitet und am 03.10.2026 an einem eigenen Export des Autors bestätigt (englische
Oberfläche, Land DE: Datum `15 Mar 2024 14:22:10`, „Buy BTC“/„Completed“; Transaktion feldgleich zum deutschen Export derselben Trades).
Zusätzlich deckt sich die Form mit einer veröffentlichten Beispieldatei (rotki-Testdaten).

```
Handels-ID,Datum/Zeit,Markt,Preis,Abweichung,Betrag in BTC,Betrag,Währung,
Transaktionsgebühr,Handelsgebühr BTC,Handelsgebühr BSQ,Käufer-Kaution,
Verkäufer-Kaution,Angebotstyp,Status

Trade ID,Date/Time,Market,Price,Deviation,Amount in BTC,Amount,Currency,
Transaction Fee,Trade Fee BTC,Trade Fee BSQ,Buyer Deposit,Seller Deposit,
Offer type,Status
```

- Nur `Status=Abgeschlossen`/`Completed` + `Angebotstyp=BTC kaufen`/`Buy BTC` wird geparst; `BTC verkaufen`/`Sell BTC` → Warnung
  (manual_sales.csv). Andere Status (`Abgebrochen`/`Canceled`, `Vermittelt`/`Arbitrated`, `Mediiert`/`Mediated`) werden gezählt.
- `Betrag in BTC`/`Amount in BTC` → btc_amount, `Betrag`/`Amount` → eur_amount (Bisq rundet Fiat-Volumen auf ganze EUR),
  `Preis`/`Price` → eur_price_per_btc. Zahlen immer mit Punkt, ohne Tausendertrennung (bitcoinj `MonetaryFormat`, sprachunabhängig).
- Gebühren: `Transaktionsgebühr`/`Transaction Fee` + `Handelsgebühr BTC`/`Trade Fee BTC` (beide in BTC) × Preis = fee_eur, zusätzlich fee_btc
- Kautionen (`Käufer-/Verkäufer-Kaution`, `Buyer/Seller Deposit`) sind KEINE Gebühren — werden ignoriert
- **Datum/Zeit** = lokale Systemzeit ohne Zeitzone (als Europe/Berlin gelesen), Form nach Javas `DateFormat.DEFAULT` der
  Bisq-Locale (Sprache + Land). Deutsch immer `15.03.2024 14:22:10`. Englisch je Land: `15 Mar 2024 14:22:10` (GB, DE, AT, CH),
  `Mar 15, 2024 2:22:10 PM` (US; ab Java 20 mit schmalem Leerzeichen U+202F vor PM), `… p.m.` (CA), `… pm` (AU),
  `15-Mar-2024 …` (IN), `15/03/2024 …` (NZ), September auch als `Sept`. `bisq.parse_datetime_en` nimmt alle; unlesbar → harter Fehler.
- **Altcoin-Märkte** (`Markt`/`Market` ohne `BTC/`-Präfix, z. B. `XMR/BTC`, `BSQ/BTC`): `XMR kaufen`/`Buy XMR` = BTC hergegeben =
  Veräußerung von BTC; `XMR verkaufen`/`Sell XMR` = Anschaffung von BTC gegen Altcoin. Beides laute interne Warnung mit Anweisung
  (manual_sales.csv bzw. manual_buys.csv mit EUR-Wert), nie stilles Zählen.
- Datei wird mit `utf-8-sig` gelesen (BOM aus Excel/LibreOffice stört nicht); GUI-Erkennung an `Handels-ID,Datum/Zeit,` bzw. `Trade ID,Date/Time,`
- **`no_kyc=True`** — erscheint NICHT im offiziellen Finanzamt-Report

### Sammelimport: CoinTracking / Blockpit (`Broker/cointracking*.csv`, `Broker/blockpit*.csv`, `Broker/sammelimport*.csv`)

Parser `src/parsers/sammelimport.py`. Erkennung am Inhalt (fünf Kopfzeilen), Trennzeichen `,` oder `;`. **Aus der
Dokumentation und veröffentlichten Beispieldateien abgeleitet, noch nicht an einem echten Export bestätigt** — jede Datei
erzeugt eine sichtbare Warnung im Steuerreport (Dateiname im offiziellen Kanal redigiert).

```
CT_IMPORT  "Type","Buy Amount","Buy Currency","Sell Amount","Sell Currency","Fee","Fee Currency","Exchange","Trade-Group","Comment","Date"
           [,"Liquidity pool (optional)","Tx-ID (optional)","Buy Value in Account Currency (optional)","Sell Value in Account Currency (optional)"]
CT_EXPORT  "Type","Buy","Cur.","Sell","Cur.","Fee","Cur.","Exchange","Group","Comment","Date"          (leer = "-")
CT_FULL    Type,Buy,Cur.,Value in BTC,Value in EUR,Sell,Cur.,Value in BTC,Value in EUR,Spread,Exchange,Group,Date
BP_NEW     Date (UTC),Integration Name,Label,Outgoing Asset,Outgoing Amount,Incoming Asset,Incoming Amount,Fee Asset,Fee Amount,Trx. ID,Comments,Source Type,Source Name
BP_OLD     Blockpit ID;Timestamp;Source Type;Source Name;Integration;Transaction Type;Outgoing Asset;Outgoing Amount;Incoming Asset;Incoming Amount;Fee Asset;Fee Amount;Transaction ID;Note;Merge ID
```

- Quellen: CoinTracking-Importseite (`cointracking.info/import/import_csv/`), Blockpit-Hilfecenter („How to export my transactions
  as a CSV file"), veröffentlichte Beispieldateien (rotki-Testdaten: CT_EXPORT, BP_OLD, Bisq EN), Formatwissen aus BittyTax (CT_FULL,
  BP_NEW-Vorlage). Kein fremder Code.
- **Konto = Wallet:** Spalte `Exchange` (CT) bzw. `Source Name` (Blockpit, interner Name; der selbst vergebene
  `Integration Name` nur, wenn er das Konto als noKYC ausweist oder `Source Name` leer ist) wird `source` und `wallet`; `direct=False`. Der Kontoname erscheint als „Quelle" in den Reports und
  unter „Datenquellen" im Nachweis (`parsers.aggregate_sources`). Leer/„no exchange" → `CoinTracking`/`Blockpit`.
- **Zeit:** CT ohne Zeitzone → Europe/Berlin (Zeit der Kontoeinstellung, Annahme deutscher Nutzer); Blockpit `Date (UTC)`/`Timestamp`
  → UTC. Formen `TT.MM.JJJJ HH:MM[:SS]`, `JJJJ-MM-TT HH:MM[:SS]`, ISO mit Offset/`Z`. Schrägstrich-Daten (`5/9/2017`) → harter Fehler.
- **Abbildung (nur BTC, Zeilen ohne BTC-Bezug still übersprungen):** Trade BTC←EUR/USD/CHF → BUY (Gebühr Fiat → `fee_eur`,
  Gebühr BTC → `fee_btc` + Einstand wie Bisq); Trade Fiat←BTC → SELL (Erlös vor Gebühr); Trade BTC↔Krypto (auch USDT) nur mit
  EUR-Wert der BTC-Seite (CT_FULL `Value in EUR`, USD/CHF umgerechnet), sonst laute Warnung; Deposit → TRANSFER_IN; Withdrawal →
  TRANSFER_OUT mit Betrag **ohne** Gebühr (`fee_btc` separat — Annahme wie BitBox/21bitcoin, am echten Export prüfen);
  `Fee`/`Other Fee` in BTC → Gebührenabgang (Menge 0); BTC-Gebühr an einer Nicht-BTC-Zeile ebenso; Income/Mining/Staking/Airdrop/
  Reward/Lending mit EUR-Wert → BUY mit Hinweis „Einordnung des Zuflusses prüfen", sonst Warnung; Spend/Payment mit EUR-Wert
  → SELL, sonst Warnung; Gift(out)/Donation → GIFT_OUT; Gift(in) → immer Warnung, nicht verarbeitet
  (Anschaffungsdaten des Schenkers gelten); Lost/Stolen/Margin → Warnung, Bestand bleibt; `Non-Taxable (In/Out)` →
  wie Deposit/Withdrawal; unbekannte Typen mit BTC → Warnung.
- **noKYC:** Kontoname nennt Bisq/RoboSats/Hodl Hodl/Peach/AgoraDesk/lnp2pbot/RetoSwap/Haveno/Mostro/Vexl oder „noKYC“ (`parsers.is_nokyc_account`: „Robo Sats“,
  „Hodl-Hodl“ zählen mit, immer der volle Name, bei Blockpit beide Namensspalten), oder Dateiname enthält `nokyc` (`parsers.is_nokyc_name`, GUI-Typ
  „CoinTracking/Blockpit-Export (noKYC)") → `no_kyc=True`. Das Log listet die Konten je Klasse.
- **Doppelt geladene Wallet:** gleiche TX-ID in gleicher Richtung wie BitBox/Broker-Export → Warnung (`main._warn_double_loaded_wallets`).
- Fixtures: `tests/fixtures/sammel_*.csv` (eigene Werte), Tests `tests/test_sammelimport.py`. Bewusst **nicht** in `examples/`, solange das
  Format unbestätigt ist.

### Broker: Strike (`Broker/strike_YYYY.csv`)
CSV, Komma-getrennt, UTF-8 (mehrere Dateien pro Jahr möglich, Pattern: `strike_*.csv`):

```
Transaction ID,Time (UTC),Status,Transaction Type,Amount EUR,Fee EUR,Amount BTC,Fee BTC,Description,Exchange Rate,Transaction Hash
```

- `Time (UTC)`: Format `Mon DD YYYY HH:MM:SS` (UTC)
- Relevante `Transaction Type`-Werte:
  - `Purchase`: BTC-Kauf — `Amount EUR` negativ (abs nehmen), `Fee EUR`, `Amount BTC`, `Exchange Rate`
  - `Send`: BTC-Auszahlung an eigene Wallet — `Amount BTC` negativ (abs nehmen), kein EUR-Betrag.
    `Amount BTC` **enthält** die Netzwerkgebühr `Fee BTC` (geprüft am echten Export gegen den
    BitBox-Eingang derselben TX-ID): übertragen = `|Amount BTC| − Fee BTC`, die Gebühr ist eine
    Veräußerung des Gebührenanteils (`fee_btc`). `Transaction Hash` = On-Chain-TX-ID.
  - `Receive`: BTC-Eingang ohne Kaufpreis (Trinkgeld/Spende) — TRANSFER_IN, `eur_amount = 0`
  - `Deposit`: EUR-Einzahlung — irrelevant

### Broker: Pocket (`Broker/Pocket*.csv`)
CSV, Komma-getrennt, UTF-8 (mehrere Dateien möglich, Pattern: `Pocket*.csv`).
Transaktionen kommen als Dreier-Gruppen (deposit / exchange / withdrawal):

```
type,date,value.currency,value.amount,cost.currency,cost.amount,fee.currency,fee.amount,price.amount
```

- `type=exchange` mit `cost.currency=EUR` (oder `CHF`/`USD`): BTC-Kauf
- `type=exchange` mit `cost.currency=BTC`: BTC-Verkauf
- Zugehörige `deposit`-Zeile mit gleichem Timestamp enthält Betrag der Gegenseite
- **CHF/USD-Käufe** (Pocket ist ein Schweizer Dienst): EUR-Kurs aus der gebündelten
  EZB-Tabelle via `fx_rates` — wie bei Swissquote
- Pocket hält keinen Bestand (`direct=True`): ein Kauf wird dem Eingang in der eigenen
  Wallet zugeordnet (Lieferung), ein Verkauf dem Abgang, aus dem er bedient wurde.

### Manuelle Käufe (`manual_buys.csv`)
CSV, Komma-getrennt, UTF-8. Unbekannte Spalten sind ein harter Fehler.

```
date,btc_amount,eur_amount,note,kyc,wallet
2024-03-10,0.01000000,550.00,P2P Kauf,,
2024-12-01,0.00200000,190.00,Coinbase Kauf,ja,wallet1
```

- `date` = `YYYY-MM-DD` (12:00 UTC), `eur_amount` = gezahlter Gesamtbetrag
- `kyc`: `ja` (auch `1`, `x`, `WAHR`; `parsers.parse_flag`) → KYC-Kauf (Broker ohne Parser, im Finanzamt-Report); leer/`nein` → noKYC,
  Unbekanntes bricht ab
- `wallet` (optional): eigene Wallet, an die geliefert wurde — Dateiname des BitBox-Exports
  ohne `.csv` oder ein Broker. Leer → Lieferung über den passenden Eingang automatisch.
  Unbekannter Name oder KYC-Kauf in eine noKYC-Wallet (und umgekehrt) → harter Fehler.

### Manuelle Verkäufe (`manual_sales.csv`)

```
date,btc_amount,eur_amount,note,no_kyc,wallet
2024-06-15,0.00300000,195.00,Privatverkauf,,wallet1
```

- `no_kyc`: `ja` → Verkauf aus dem noKYC-Bestand (nur interner Report). **Umgekehrte
  Polarität** zu `kyc` in `manual_buys.csv`. Leer, obwohl die Notiz noKYC sagt → Abbruch (r3a-1).
- `wallet` (optional): Wallet, aus der verkauft wurde. Leer → aus dem passenden Abgang der
  Wallet ermittelt; ohne Abgang aus Beständen ohne bekannten Verwahrort, mit Warnung.

### Übertrags-Zuordnung (`transfer_zuordnung.csv`)
Nur nötig, wenn die automatische Zuordnung (TX-ID, sonst Betrag in ±48 h, Lieferung nach einem Direktkauf bis 30 Tage)
nicht greift — typisch: mehrere Bisq-Käufe in einer Auszahlung, Eingang mehr als 48 h nach dem Abgang.

```
datum_abgang,von,menge_abgang,datum_eingang,nach,menge_eingang,notiz
2024-11-05,bisq,0.00250000,2024-11-25,nokyc_wallet,0.00394500,Sammelauszahlung
2024-11-20,manual,0.00150000,2024-11-25,nokyc_wallet,0.00394500,Sammelauszahlung
```

- Eine Zeile = eine Verbindung „abgebend → aufnehmend“. Abgebend: Abgang (BitBox `sent`,
  Broker-Auszahlung) oder Direktkauf (Pocket, Bisq, manual); aufnehmend: Eingang oder
  Direktverkauf. Mehrere Zeilen mit demselben Eingang = Sammelauszahlung.
- Datum (deutsches Kalenderdatum), Wallet und Menge wie in Warnung bzw. internem
  Wallet-Abgleich. Wallet: BitBox-Dateiname ohne `.csv`, Broker oder `manual`.
- Bei einem Direktkauf wandert genau dessen Lot (abzüglich einer BTC-Handelsgebühr).
- Nicht auffindbare oder mehrdeutige Zeile, KYC↔noKYC → harter Fehler.

---

## Output-Format (Text-Report)

```
=== Bitcoin Steuerreport Deutschland — 2024 ===
Erstellt: 2025-03-26  |  Methode: FiFo  |  Veräußerungsfrist: ein Jahr  |  § 23 EStG

KÄUFE 2024
Datum        Quelle       BTC-Betrag    Kurs EUR/BTC    Gebühr EUR   Einstand EUR
2024-01-15   21bitcoin      0.00823126    41.000,00          6,00        343,88
...

STEUERPFLICHTIGE VERÄUSSERUNGEN (Veräußerung innerhalb eines Jahres)
------------------------------------------------------------------
Verkauf: 2024-09-15  Bison  0.13908920 BTC  @  96.590,18 EUR/BTC  =  13.434,65 EUR
  Lot 1: Kauf 2024-02-01  0.05000000 BTC  @  45.000,00 EUR/BTC  →  Gewinn:  2.579,50 EUR  (227 Tage)
  Lot 2: Kauf 2024-03-15  0.08908920 BTC  @  61.000,00 EUR/BTC  →  Gewinn:    222,70 EUR  (184 Tage)
  Summe Gewinn steuerpflichtig: 2.802,20 EUR

STEUERFREIE VERÄUSSERUNGEN (Veräußerung nach mehr als einem Jahr)
------------------------------------------------------------------
Verkauf: 2024-06-01  Bison  0.00500000 BTC  @  65.000,00 EUR/BTC  =  325,00 EUR
  Lot 1: Kauf 2022-05-10  0.00500000 BTC  @  32.000,00 EUR/BTC  →  Gewinn:    165,00 EUR  (752 Tage) STEUERFREI

ZUSAMMENFASSUNG 2024
  Gesamterlöse Veräußerungen:          13.759,65 EUR
  Anschaffungskosten (FiFo):            8.952,25 EUR
  Gebühren gesamt:                         80,20 EUR
  ─────────────────────────────────────────────────
  Gewinn steuerpflichtig (bis 1 Jahr):  2.802,20 EUR
  Gewinn steuerfrei (über 1 Jahr):        165,00 EUR
  Freigrenze 2024 (1.000 EUR):          → ÜBERSCHRITTEN — voller Betrag zu versteuern
```
