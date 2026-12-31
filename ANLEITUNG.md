# BTC Steuertool — Anleitung

## Was macht dieses Tool?

Es liest deine CSV-Dateien von BitBox, 21bitcoin, Bison, Swissquote, Strike, Pocket und Bisq (sowie
Sammelexporte aus CoinTracking und Blockpit sowie Exporte aus Sparrow, Electrum, Trezor Suite und Ledger Wallet (früher Ledger Live), noch unbestätigt) und berechnet daraus automatisch, welche Bitcoin-Verkäufe steuerpflichtig oder steuerfrei waren.
Die Berechnung folgt der deutschen FiFo-Methode je Wallet (§ 23 EStG, BMF-Schreiben vom
06.03.2025, Rn. 61 f.): BTC, die länger als ein Jahr gehalten wurden, sind beim Verkauf steuerfrei.

**Ohne Terminal?** Die Web-Version unter https://api.alien-investor.org/steuertool/
macht dasselbe im Browser — kostenlos, ohne Upload, ohne Account. Als App gibt es das Tool für
Android und als Flatpak für den Linux-Desktop: https://alien-investor.org/btc-steuertool.html#app. Diese Anleitung
beschreibt das Kommandozeilen-Tool; die Bedienung der Web-Version und der Apps steht im Handbuch dort („?“ oben),
ein Video dazu unter https://alien-investor.org/steuertool-guide.html.

---

## Erste Einrichtung (einmalig)

Voraussetzung: Python 3.10 oder neuer. Öffne ein Terminal im Projektordner und führe aus:

**Mac/Linux:**
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p bitbox Broker
```

**Windows:**
```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
mkdir bitbox
mkdir Broker
```

Die Ordner `bitbox/` und `Broker/` sowie die Dateien `manual_buys.csv` und
`manual_sales.csv` existieren nicht im Repository — sie sind in `.gitignore`
eingetragen damit deine persönlichen Finanzdaten nie versehentlich auf GitHub
landen. Du musst sie bei Bedarf selbst anlegen:

- `bitbox/` und `Broker/` → einmalig mit den mkdir-Befehlen oben anlegen
- `manual_buys.csv` → im Projektordner anlegen wenn du noKYC-Käufe hast (Robosats, P2P, Bargeld — Bisq-CSV direkt nach `Broker/`)
- `manual_sales.csv` → im Projektordner anlegen wenn du private P2P-Verkäufe hast

Das richtest du nur einmal ein. Danach brauchst du nur noch die Befehle unten.

---

## Tägliche Nutzung

### Report für ein bestimmtes Jahr

```bash
.venv/bin/python src/main.py --year 2025
```

Gibt den Steuerreport für 2025 aus und speichert ihn unter `reports/steuerreport_2025.txt`.

---

### Report für alle Jahre auf einmal

```bash
.venv/bin/python src/main.py --all
```

Erzeugt Reports für jedes Jahr in dem Transaktionen vorhanden sind.

---

### Zusätzlich CSV-Dateien exportieren

```bash
.venv/bin/python src/main.py --year 2025 --csv
```

Speichert zusätzlich zwei CSV-Dateien:
- `reports/kaeufe_2025.csv` — alle Käufe des Jahres
- `reports/verkaeufe_2025.csv` — alle Verkäufe mit FiFo-Aufschlüsselung

Nützlich wenn dein Steuerberater die Daten in Excel öffnen möchte.

---

### Formaler Nachweis für Steuerberater oder Finanzamt

```bash
.venv/bin/python src/main.py --year 2025 --nachweis
```

Erzeugt ein lesbares Dokument (`reports/steuernachweis_2025.txt`) mit:
- Deckblatt mit Ergebnis-Zusammenfassung
- Detailnachweis für jeden Verkauf, auch für steuerfreie (Kaufdatum, Haltedauer in Tagen, steuerfrei/pflichtig)
- in Bitcoin bezahlte Gebühren und Schenkungen
- die Umbuchungen, über die die verkauften Bitcoin in die verkaufende Wallet kamen
- Erklärung der Methodik und die Exporte, die als Beleg dienen

Der Nachweis enthält nur, was das Steuerjahr betrifft. Die Käufe des Jahres, die übrigen
Umbuchungen und die Bestände zum 31.12. stehen im Steuerreport.

Dieses Dokument kann man ausdrucken und dem Steuerberater oder Finanzamt vorlegen.

**Hinweis:** Die `.txt`-Datei direkt ausdrucken oder als Datei weitergeben — nicht in PDF
konvertieren. PDF-Konverter zerstören die Spaltenausrichtung der Tabellen.

**Belege:** Der Nachweis enthält zwar die Kaufdaten, belegt aber nicht, dass diese Käufe
wirklich stattgefunden haben. Das tun die Original-CSVs der Broker, die der Nachweis unter
„Datenquellen“ nennt. Von dir aus mitschicken musst du sie nicht. Bewahre sie aber auf: Das
Finanzamt kann sie anfordern (§ 97 AO, BMF-Schreiben vom 06.03.2025, Rn. 101). Wer
Rückfragen vermeiden will, legt sie gleich bei.

---

### Alles auf einmal (empfohlen am Jahresende)

```bash
.venv/bin/python src/main.py --year 2025 --csv --nachweis
```

---

### Getrenntes Datenverzeichnis (z.B. für ein zweites Portfolio)

```bash
.venv/bin/python src/main.py --data-dir /pfad/zum/anderen/verzeichnis/ --all
```

Das Datenverzeichnis muss die gleiche Struktur haben (`bitbox/`, `Broker/`, optional `manual_buys.csv` / `manual_sales.csv`).

---

## Wo liegen die Ergebnisse?

Alle erzeugten Dateien landen im Ordner `reports/`:

```
reports/
├── steuerreport_2025.txt     ← Vollständige Übersicht mit Käufen und Beständen (auf Anforderung)
├── steuernachweis_2025.txt   ← Formaler Nachweis (druckfertig, für Finanzamt)
├── nokyc_intern_2025.txt     ← noKYC-Käufe und -Verkäufe, eigene Buchführung (nicht beilegen)
├── wallet_abgleich_intern_2025.txt ← Wallet-Namen, Zuordnung der Überträge, nicht ungefragt weitergeben
├── kaeufe_2025.csv           ← Käufe als Tabelle (für Excel)
└── verkaeufe_2025.csv        ← Verkäufe mit FiFo-Details (für Excel)
```

**Wichtig:** `nokyc_intern_YYYY.txt` wird nur erzeugt, wenn du Bisq-/noKYC-Daten hast oder es einen Hinweis dazu gibt.
Sie ist für deine eigene Buchführung und gehört nicht in die Belegkette des offiziellen
Nachweises. Steuerpflichtige Gewinne aus noKYC-Verkäufen stehen dort und zählen für die
Steuererklärung trotzdem mit (siehe „Zur Rechtslage“ im Abschnitt noKYC-Käufe).

`wallet_abgleich_intern_YYYY.txt` ist ebenfalls intern und geht nicht ungefragt weiter: Sie nennt deine Wallets mit
echten Namen (Dateinamen der BitBox-Exporte), listet alle Übertrags-Zuordnungen und offenen
Punkte und vergleicht die walletbezogene Rechnung mit der früheren gemeinsamen Rechnung über
alle Wallets. In den offiziellen Dokumenten heißt deine Wallet nur „BitBox-Wallet“, bei
mehreren „BitBox-Wallet 1“, „BitBox-Wallet 2“ und so weiter.

---

## Was dem Steuerberater / Finanzamt übergeben werden soll

Der Nachweis für steuerfreie oder steuerpflichtige Verkäufe besteht immer aus zwei Teilen:
der **Berechnung** (was das Tool erzeugt) und den **Originalbelegen** (die CSVs der Broker).
Beides zusammen ergibt die vollständige Nachvollziehbarkeit.

| Dokument | Zweck |
|----------|-------|
| `reports/steuernachweis_JAHR.txt` | Hauptdokument: Berechnung, FiFo-Nachweis, Haltedauer |
| Original-CSV des Brokers | Originalbeleg: belegt Kauf- und Verkaufsdaten |
| `reports/kaeufe_JAHR.csv` / `verkaeufe_JAHR.csv` | Optional: für Steuerberater der Zahlen in Excel prüfen möchte |
| `reports/steuerreport_JAHR.txt` | Nur auf Anforderung: alle Käufe, Umbuchungen und Bestände zum 31.12. (BMF-Schreiben vom 06.03.2025, Rn. 103 f.) |

Das Tool zeigt im Steuernachweis unter "Quelle" genau welcher Broker welches Lot geliefert hat.
Waren Käufe bei mehreren Brokern beteiligt, müssen auch deren CSVs beigelegt werden.

**Nicht beteiligte Broker weglassen:** Nur die CSVs der Broker beilegen, die der
Steuernachweis unter „Datenquellen“ nennt. CSVs anderer Broker belegen nichts, was im
Nachweis steht. "Gesamt"-CSVs enthalten zudem Vorgänge aus anderen Jahren, die für diesen
Nachweis keine Rolle spielen.

**Warum steuerfreie Verkäufe im Nachweis stehen:** In die Anlage SO gehören nur Veräußerungen
innerhalb eines Jahres nach der Anschaffung. Ab dem Steuerjahr 2026 erhält das
Bundeszentralamt für Steuern aber von Krypto-Dienstleistern in der EU die Jahressummen deiner
Käufe und Verkäufe, auch der steuerfreien (Kryptowerte-Steuertransparenzgesetz). Der Nachweis
erklärt, warum diese Verkäufe nicht in der Anlage SO stehen, bevor das Finanzamt danach fragt.

**Ausnahme ab dem Steuerjahr 2026 (Anlage SO, Zeile 49):** Das Formular fragt nach der Summe der
Veräußerungspreise von Kryptowerten, die du länger als ein Jahr gehalten hast. Im Vordruck steht dazu
„Nur bei Eintragungen in den Zeilen 44 bis 48“ (gegebenenfalls „0“). Die ELSTER-Hilfe bittet ohne diese
Bedingung darum, zur Vermeidung von Rückfragen. Steuerreport und Steuernachweis nennen die Summe für die
KYC-Bitcoin. Hast du auch noKYC-Bitcoin verkauft, zählt die gemeinsame Summe in `nokyc_intern_JAHR.txt`.
Andere Kryptowerte musst du dazurechnen.

### Was nicht beigelegt wird

Genauso wichtig wie die richtigen Unterlagen: zu wissen, was nicht in die Belegkette gehört.
„Nicht beilegen“ heißt: nicht ungefragt mit der Erklärung einreichen. Fordert das Finanzamt
Unterlagen an (Mitwirkungspflicht), gilt das für alle deine Bestände und Wallets.

| Datei | Warum nicht |
|-------|-------------|
| `reports/nokyc_intern_JAHR.txt` | Interne noKYC-Übersicht für die eigene Buchführung — steuerpflichtige Gewinne daraus zählen trotzdem mit |
| `reports/wallet_abgleich_intern_JAHR.txt` | Echte Wallet-Namen und Vergleichsrechnung, nicht ungefragt beilegen |
| BitBox-CSVs (`bitbox/`) | Selbst erstellte Exporte, keine Fremdbelege. Die Belegkette besteht aus den Broker-CSVs. |
| `Broker/bisq*.csv` und `manual_buys.csv` | noKYC-Quellen für die interne Buchführung (mit `kyc=ja` erfasste Käufe stehen im offiziellen Nachweis, Beleg ist dann der Export des Brokers) |
| `fx_cache.json` und Quellcode | Technische Dateien, für das Finanzamt irrelevant |

**Wallet-Notizen sachlich halten:** Die Notiz-Felder in den BitBox-CSVs sind private
Anmerkungen und stehen in keinem Finanzamt-Dokument des Tools. Schreib kurz und sachlich,
etwa „Uebertrag" (ohne Umlaut, damit jedes Programm die Notiz sauber anzeigt). Schenkungen
und Spenden brauchen das Spendenwort (siehe „Häufige Fragen“).

---

## Wenn neue CSV-Dateien dazukommen

Einfach die neue CSV-Datei in den richtigen Ordner legen:

- BitBox-Export → `bitbox/`
- Sparrow-, Electrum-, Trezor-Suite- oder Ledger-Wallet-Export → `wallets/` (noKYC-Wallets → `wallets/nokyc/`). Das Programm
  wird am Inhalt erkannt, der Dateiname ist der Name der Wallet (Datei am besten nach der Wallet benennen, z. B. `cold.csv`;
  den Zeitstempel im Trezor-Dateinamen entfernt das Tool selbst). Bei Ledger ist jedes Konto in der Datei eine eigene
  Wallet. Diese Formate sind noch nicht an echten Exporten bestätigt — der Report zeigt eine Warnung, bitte prüfen.
- 21bitcoin-Export → `Broker/` (Dateiname muss mit `21bitcoin` beginnen)
- Bison-Export → `Broker/Bison-CSV-Gesamt.csv`
- Swissquote-Export → `Broker/Swissquote_CSV-Gesamt.csv`
- Strike-Export → `Broker/` (Dateiname muss mit `strike_` beginnen, z.B. `strike_2026.csv`)
- Pocket-Export → `Broker/` (Dateiname muss mit `Pocket` beginnen)
- Bisq-Export → `Broker/` (Dateiname muss mit `bisq` beginnen, z.B. `bisq.csv`)
- CoinTracking- oder Blockpit-Export → `Broker/` (Dateiname beginnt mit `cointracking`, `blockpit` oder `sammelimport`;
  mit `nokyc` im Namen gilt alles darin als noKYC, sonst nur Konten, deren Name „noKYC“ sagt oder Bisq, RoboSats, Hodl Hodl, Peach,
  AgoraDesk, lnp2pbot, RetoSwap (Haveno), Mostro oder Vexl nennt; die Ausgabe listet die Konten beider Klassen). Jedes Konto in der Datei wird eine eigene Wallet. Diese Formate sind
  noch nicht an echten Exporten bestätigt — der Report zeigt eine Warnung, bitte Beträge, Gebühren und Zeitzone prüfen.
  Eine Wallet nie doppelt laden (Sammelimport und eigener Export).

Bei Bison und Swissquote: neue Transaktionen in die bestehende Datei einfügen.
Bei Strike, Pocket und Bisq: einfach eine neue Datei ablegen, das Tool liest alle automatisch ein.

Für manuelle Einträge direkt im Projektordner (nicht in einem Unterordner):
- `manual_buys.csv` → Käufe manuell: noKYC (Robosats, P2P, Bargeld) oder mit Spalte `kyc=ja` auch KYC-Broker ohne eigenen Parser — eine Zeile pro Kauf
- `manual_sales.csv` → private P2P-Verkäufe — eine Zeile pro Verkauf
- `transfer_zuordnung.csv` → optional: Überträge von Hand verbinden, wenn die automatische
  Zuordnung nicht greift (Format in `docs/DATENFORMATE.md`, siehe auch „Häufige Fragen“)

Diese Dateien existieren nicht im Repository (gitignored) — einfach neu anlegen und befüllen.
Das Format ist in den Abschnitten "noKYC-Käufe" und "Private Verkäufe" weiter unten beschrieben.

Danach einfach den gewünschten Befehl neu ausführen — das Tool liest immer alle Dateien neu ein.

---

## noKYC-Käufe (Bisq, Robosats, P2P, Bargeld)

Wenn du BTC ohne KYC-Broker gekauft hast — über Bisq, Robosats, HodlHodl, direkt
von Person zu Person oder gegen Bargeld — gibt es drei Wege:

### Option A: Bisq-CSV direkt importieren (empfohlen für Bisq-Nutzer)

Bisq 1 (die klassische Desktop-App, nicht Bisq 2/Bisq Easy) bietet einen CSV-Export unter „Portfolio → Verlauf → Als CSV exportieren"
(englische Oberfläche: „Portfolio → History → Export to CSV"). Das Tool liest die deutschen und die
englischen Spaltenköpfe; bei einer anderen Oberflächensprache die Sprache unter
Einstellungen → Voreinstellungen umstellen und neu exportieren. Bisq speichert als `tradeHistory.csv`:
die Datei als `bisq.csv` (jeder Name, der mit `bisq` beginnt) in den `Broker/`-Ordner legen.
Das Tool liest sie automatisch ein und erkennt alle abgeschlossenen Käufe. Verkäufe über Bisq und
Trades auf Altcoin-Märkten (z. B. XMR/BTC) bewertet das Tool nicht selbst, sondern meldet sie im
internen Report mit Anweisung (`manual_sales.csv` bzw. `manual_buys.csv`).

### Option B: Manuelle Eingabe via `manual_buys.csv`

Für Robosats, HodlHodl, P2P oder Bargeldkäufe — also alles ohne CSV-Export:

```csv
date,btc_amount,eur_amount,note,kyc,wallet
2024-03-10,0.01000000,550.00,Robosats Trade,,
2024-07-22,0.00500000,280.00,P2P Kauf,,
2024-12-01,0.00200000,190.00,Coinbase Kauf,ja,wallet1
```

- `date`: Datum im Format YYYY-MM-DD
- `btc_amount`: gekaufte BTC-Menge
- `eur_amount`: gezahlter EUR-Betrag (Gesamtbetrag inkl. etwaiger Gebühren)
- `note`: Freitext zur eigenen Dokumentation (z.B. Trade-ID, Quelle)
- `kyc` (optional): `ja` → Kauf bei einem **KYC-Broker, für den es (noch) keinen
  eigenen Parser gibt** (z.B. Coinbase, Kraken). Der Kauf landet dann im offiziellen
  Finanzamt-Report wie jeder Broker-Kauf. Leer oder fehlend → noKYC (Standard).
- `wallet` (optional): die eigene Wallet, an die geliefert wurde (Dateiname des
  BitBox-Exports ohne `.csv`). Leer → das Tool ordnet den Kauf dem passenden Eingang zu.

### Option C: Dedizierte noKYC-BitBox-Wallet

Wenn du eine eigene BitBox-Wallet nur für noKYC-Sats verwendest (z.B. Bisq-Eingang,
Wasabi-Outputs, Lightning-Swaps), kannst du deren CSV in den Unterordner `bitbox/nokyc/`
legen. Das Tool erkennt den Ordner automatisch und markiert alle Transaktionen als intern:

```
bitbox/
├── wallet1.csv           ← normale KYC-Wallet
└── nokyc/
    └── nokyc_wallet.csv  ← noKYC-Wallet, eigene Buchführung (nicht beilegen)
```

Alle Wallet-Bewegungen aus `bitbox/nokyc/` erscheinen:
- **nicht** in `steuerreport_*.txt` oder `steuernachweis_*.txt`
- **nur** in `nokyc_intern_*.txt` unter "noKYC-WALLET-AKTIVITÄT"

So hältst du Saldo und Bewegungen dieser Wallet in der eigenen Buchführung nach, getrennt
von den Finanzamt-Dokumenten. Ein Verkauf aus dieser Wallet ist ein Verkauf wie jeder andere:
Haltefrist und Freigrenze gelten genauso (siehe „Zur Rechtslage“ unten). Den Verkauf trägst
du in `manual_sales.csv` mit `no_kyc=ja` ein, eine Zahlung mit Bitcoin ebenso. Ohne Eintrag
bucht das Tool den Abgang als Übertrag in eine nicht eingelesene Wallet und rechnet keinen Gewinn.

### Wie noKYC-Käufe im Report erscheinen

noKYC-Käufe tauchen in **keiner** der Finanzamt-Dateien auf:

- `steuerreport_2025.txt` — enthält **keine** noKYC-Daten
- `steuernachweis_2025.txt` — enthält **keine** noKYC-Daten

Das Tool erzeugt stattdessen eine eigene Datei:

- `nokyc_intern_2025.txt` — **für deine eigene Buchführung**, nicht ungefragt beilegen

Diese Datei beginnt mit einem deutlichen Hinweis:

```
========================================================================
  !! INTERN — NICHT UNGEFRAGT WEITERGEBEN !!

  Diese Datei enthält noKYC-Käufe und -Verkäufe (Bisq / Robosats / P2P)
  für die eigene Buchführung. Sie gehört nicht in die Belegkette des
  Steuernachweises. Steuerpflichtige Gewinne daraus gehören aber in die
  Steuererklärung (Abschnitt STEUERERKLÄRUNG).

  Steuernachweis:     steuernachweis_2025.txt
  Steuerreport:       steuerreport_2025.txt
========================================================================
```

Gab es im Jahr noKYC-Verkäufe oder in Bitcoin bezahlte noKYC-Gebühren, folgt der Abschnitt
**STEUERERKLÄRUNG**: der steuerpflichtige Gewinn aus KYC und noKYC zusammen, geprüft gegen
die Freigrenze, und ob und was in die Anlage SO gehört. Danach folgen die noKYC-Käufe, die
noKYC-Verkäufe mit FiFo-Zuordnung, Haltedauer und Gewinn je Lot samt Summenzeile, Gebühren in
Bitcoin und die verbleibenden noKYC-Bestände. Gab es in einem Jahr nur noKYC-Vorgänge, erzeugt
das Tool für dieses Jahr keinen Steuerreport und keinen Steuernachweis; der Kopf sagt das dann.

**Zur Rechtslage:** Die Trennung betrifft nur die Unterlagen, nicht die Steuerpflicht. Für
Verkäufe aus noKYC-Beständen gelten dieselben Regeln wie für alle anderen: Liegt zwischen Kauf
und Verkauf nicht mehr als ein Jahr, ist der Gewinn steuerpflichtig (§ 23 Abs. 1 Satz 1 Nr. 2 EStG).
Diese Gewinne zählen für die Steuererklärung mit, auch bei der Freigrenze. Steuerreport und
Steuernachweis rechnen sie nicht mit, darum steht die gemeinsame Rechnung im Abschnitt
STEUERERKLÄRUNG der internen Datei. Ob und was davon in die Anlage SO gehört, steht dort;
nenne es auch deinem Steuerberater. Fragt das Finanzamt nach, musst du auch zu diesen Beständen Auskunft
geben und Belege vorlegen (§ 90 AO, BMF-Schreiben vom 06.03.2025, Rn. 100 bis 104).

**Wichtig für den Steuernachweis:** Bei noKYC-Käufen gibt es keinen Broker-Beleg.
Eigene Aufzeichnungen aufbewahren — z.B. Bisq-Trade-History, Wallet-Transaktionsbelege
oder Kontoauszüge für den EUR-Abfluss.

---

## Private Verkäufe (Peer-to-Peer)

Wenn du BTC direkt an eine Person verkaufst — also außerhalb eines Brokers, z.B. gegen
eine Überweisung — gibt es keine CSV von einer Plattform. Dafür gibt es die Datei
`manual_sales.csv` im Projektordner.

Format (eine Zeile pro Verkauf, Spalten `no_kyc` und `wallet` optional):

```csv
date,btc_amount,eur_amount,note,no_kyc,wallet
2024-06-15,0.00500000,325.00,P2P Verkauf,,wallet1
2024-08-01,0.00300000,180.00,Verkauf aus noKYC-Bestand,ja,
```

- `date`: Datum im Format YYYY-MM-DD
- `btc_amount`: verkaufte BTC-Menge ohne Netzwerkgebühr, nicht gerundet (sonst findet das Tool den Abgang nicht)
- `eur_amount`: erhaltener EUR-Betrag (netto, ohne zusätzliche Gebühren)
- `note`: Freitext zur eigenen Dokumentation
- `no_kyc`: `ja` → Verkauf stammt aus dem noKYC-Bestand (siehe unten). Leer oder `nein` = normaler Verkauf.
  Sagt die Notiz noKYC, darf die Spalte nicht leer sein, sonst bricht die Berechnung ab.
- `wallet` (optional): Wallet, aus der verkauft wurde, oder ein eingelesener Broker (z.B. `21bitcoin`).
  Leer → das Tool nimmt den passenden Abgang einer Wallet; gibt es keinen, warnt es und bedient den Verkauf nur aus Beständen
  ohne bekannten Verwahrort.

Das Tool liest diese Datei automatisch ein und behandelt jeden Eintrag als Verkauf.
Normale Einträge tauchen im offiziellen Report unter der Quelle `manual` auf.

**Getrennte FiFo-Pools (wichtig):** KYC- und noKYC-Bestände werden in zwei strikt
getrennten FiFo-Pools geführt. Broker-Verkäufe und normale manuelle Verkäufe
verbrauchen ausschließlich KYC-Lots — ein Bisq- oder Robosats-Kauf kann dadurch
niemals in der FiFo-Zuordnung eines Finanzamt-Dokuments auftauchen.

Verkäufe mit `no_kyc=ja` verbrauchen ausschließlich den noKYC-Pool und erscheinen
**nur** in `nokyc_intern_YYYY.txt` — inklusive FiFo-Zuordnung, Haltedauer und Gewinn,
damit du die steuerliche Lage selbst beurteilen kannst.

**Wichtig für den Steuernachweis:** Bei privaten Verkäufen gibt es keinen Broker-Beleg.
Als Nachweis sollten Kontoauszug (EUR-Eingang) und ggf. Kommunikation mit dem Käufer
aufbewahrt werden.

---

## Was bedeuten die Ergebnisse?

**Steuerpflichtiger Gewinn** — dieser Betrag muss in der Steuererklärung in der
Anlage SO (Sonstige Einkünfte) angegeben werden.

**Steuerfreier Gewinn** — muss nicht angegeben werden (Veräußerung nach mehr als einem Jahr).
Ab 2026 können aber die Veräußerungspreise dieser Verkäufe gefragt sein, siehe Zeile 49 weiter oben.

**Freigrenze** — Liegt der Gesamtgewinn aus privaten Veräußerungsgeschäften eines Jahres
unter 600 EUR (bis 2023) bzw. unter 1.000 EUR (ab 2024), bleibt er steuerfrei
(§ 23 Abs. 3 Satz 5 EStG). Erreicht er die Grenze, ist der **gesamte** Gewinn
steuerpflichtig, nicht nur der Teil darüber. Mit zählen auch andere private
Veräußerungsgeschäfte des Jahres (etwa Gold) und Gewinne aus noKYC-Verkäufen;
Steuerreport und Steuernachweis prüfen die Grenze nur mit ihren eigenen Zahlen.

**Verbleibende BTC-Bestände** — zeigt dir welche Lots du noch hältst, mit Kaufdatum
und Einstandspreis. Erscheint am Ende des laufenden Jahres-Reports.

---

## Häufige Fragen

**Muss ich die CSV-Dateien aktuell halten?**
Ja. Das Tool kann nur auswerten was in den CSV-Dateien steht. Exportiere am
Jahresende (oder vor der Steuererklärung) frische CSVs von allen Plattformen.

**Was ist mit den Überträgen zwischen meinen Wallets?**
Die erkennt das Tool automatisch: zuerst an der Transaktions-ID, sonst am Betrag (mit oder
ohne Gebühr) innerhalb von 48 Stunden, bei Lieferungen nach einem Kauf über Pocket, Bisq oder
`manual_buys.csv` bis 30 Tage. Der übertragene Bestand ist kein steuerpflichtiger
Vorgang (BitBox ↔ Bison, BitBox ↔ 21bitcoin usw.). Da FiFo walletbezogen gerechnet wird
(BMF-Schreiben vom 06.03.2025, Rn. 62), gibt die abgebende Wallet ihre ältesten Einheiten ab;
Kaufdatum und Einstand wandern mit in die empfangende Wallet. Ein Abgang ohne passenden
Eingang gilt als Übertrag in eine nicht eingelesene eigene Wallet und wird gemeldet — nie
still als Verkauf gebucht. Deshalb immer die Exporte aller Wallets einlesen. Sonderfälle
(Sammelauszahlung, Eingang erst nach Tagen) löst `transfer_zuordnung.csv`, Format in
`docs/DATENFORMATE.md`. **Die Gebühr aber nicht:** Netzwerk- und Auszahlungsgebühren,
die du in Bitcoin bezahlst, gibst du im Tausch für eine Dienstleistung her — das ist
nach der Systematik des BMF-Schreibens vom 06.03.2025 (Rn. 33, 54, 60) eine kleine
Veräußerung des Gebührenanteils. Das Tool bewertet sie zum Tagesschlusskurs
(Bitstamp BTC/EUR, Tabelle liegt im Tool unter `src/data/`, offline), rechnet den
Gewinn nach FiFo aus und weist ihn im Report unter „GEBÜHREN IN BITCOIN" aus. In der
Regel geht es um Cent-Beträge — aber so stimmt der ausgewiesene Bestand mit deiner
Wallet überein, und nichts wird verschwiegen.

Fehlt für ein Datum der Kurs (Tabelle endet davor), bucht das Tool den Abgang trotzdem,
markiert die Zeile mit „OHNE KURS" und warnt. Dann `python tools/update_btc_prices.py`
ausführen.

**Ich habe Bitcoin verschenkt oder gespendet — wie erfasse ich das?**
Schreib in der BitBox-App ein Schenkungs-/Spendenwort in die Notiz der Transaktion, in Sparrow,
Electrum oder Trezor Suite in das Label
(z.B. „Spende an …", „Geschenk für …", „Schenkung"), bevor du exportierst. Das Tool
stuft solche `sent`-Zeilen als unentgeltliche Übertragung ein: keine Veräußerung, kein
Gewinn — aber die Bitcoin verlassen deinen Bestand, und der Report listet je Lot das
Anschaffungsdatum und den Einstand, weil beides für den Beschenkten weitergilt
(§ 23 Abs. 1 Satz 3 EStG). Jede so eingestufte Zeile steht sichtbar unter
„UNENTGELTLICHE ÜBERTRAGUNGEN", der Ladevorgang meldet die Anzahl — prüf sie kurz.
Notizen mit „Gutschein" oder „Gift Card" und verneinte Formen wie „kein Geschenk" wertet
das Tool nicht als Schenkung.
Die Netzwerkgebühr der Schenkung wird wie jede andere Gebühr behandelt.

**Swissquote hat manche Käufe in USD — ist das ein Problem?**
Nein. Das Tool bringt die Euro-Referenzkurse der EZB für USD und CHF mit
(`src/data/ecb_eur_daily.csv`) und rechnet ohne Internetverbindung um. An Wochenenden
und Feiertagen gilt der letzte veröffentlichte Kurs davor. Liegt ein Kauf nach dem
Datenstand der Tabelle, bricht das Tool mit einer Erklärung ab: dann eine neuere
Version holen oder den Kurs selbst in `fx_cache.json` eintragen
(`{"2026-10-05:USD": "0.88500"}`, EUR je Einheit) — ein Eintrag dort hat Vorrang.

**Kann ich dem Ergebnis vertrauen?**
Das Tool rechnet nach FiFo (First In, First Out) und walletbezogen. Das BMF-Schreiben vom
06.03.2025 lässt FiFo zu (Rn. 61) und sieht eine walletbezogene Betrachtung vor (Rn. 62).
Die Ergebnisse sollten aber immer von deinem Steuerberater geprüft werden —
besonders wenn steuerpflichtige Gewinne ausgewiesen werden.

**Warum tauchen Bisq/noKYC-Käufe nicht im Finanzamt-Report auf?**
Das ist bewusst so gestaltet: Steuerreport und Steuernachweis enthalten nur den KYC-Bestand,
noKYC-Käufe und -Verkäufe stehen getrennt in `nokyc_intern_JAHR.txt`. An der Steuer ändert
das nichts. Kauf und Halten allein sind kein steuerpflichtiger Vorgang, egal ob du über eine
KYC-Börse oder P2P gekauft hast. Gebühren, die du in Bitcoin zahlst, zählen als kleine
Veräußerung (siehe oben). Verkaufst oder tauschst du Bitcoin oder bezahlst du damit innerhalb
eines Jahres nach dem Kauf, ist der Gewinn steuerpflichtig, auch bei noKYC-Beständen und auch
ohne KYC-Börse. Den Verkauf trägst du in `manual_sales.csv` mit `no_kyc=ja` ein, eine Zahlung
mit Bitcoin ebenso. Diese Gewinne zählen für die Steuererklärung und die Freigrenze mit (siehe
„Zur Rechtslage“ im Abschnitt noKYC-Käufe).
