# BTC Steuertool

Bitcoin-Steuerberechnung für deutsche Privatanleger — § 23 EStG, FiFo-Methode.

Liest CSV-Exporte von BitBox-Wallets und Broker-Konten und erzeugt daraus
steuerrelevante Jahresberichte für das deutsche Finanzamt.

## Features

- FiFo-Engine, **walletbezogen** (BMF-Schreiben vom 06.03.2025, Rn. 61 f.): jede Wallet und jedes
  Börsenkonto ist ein eigener Bestand; bei Überträgen zwischen eigenen Wallets wandern
  Anschaffungsdatum und -kosten mit. Haltefrist von einem Jahr (§ 23 Abs. 1 Nr. 2 EStG i.V.m.
  §§ 187 Abs. 1, 188 Abs. 2 BGB) — steuerfrei / steuerpflichtig je Lot
- **Überträge automatisch zugeordnet** (Transaktions-ID, sonst Betrag und Zeit in ±48 h, Lieferungen nach einem
  Kauf über Pocket, Bisq oder `manual_buys.csv` bis 30 Tage), Sonderfälle über `transfer_zuordnung.csv`;
  Abgänge ohne Gegenstück werden gemeldet, nie still als Verkauf gebucht.
  Interner Wallet-Abgleich `wallet_abgleich_intern_*.txt` (echte Wallet-Namen, Vergleich zur
  gemeinsamen Rechnung) — nicht ungefragt beilegen
- Freigrenze automatisch berücksichtigt (600 EUR bis 2023 / 1.000 EUR ab 2024;
  steuerfrei bleibt nur ein Gesamtgewinn **unter** der Grenze, § 23 Abs. 3 EStG)
- **Kein stiller Datenverlust:** Zeilen, die ein Parser nicht verarbeiten kann
  (z.B. ein noch nicht unterstützter Verkaufstyp), erzeugen eine deutliche
  Warnung im Report — statt kommentarlos zu fehlen
- **Dedup:** identische Transaktionen in überlappenden Exporten desselben
  Brokers (Jahres- + Gesamtexport) werden erkannt und nur einmal gezählt
- Steuerjahr und Haltefrist nach **deutschem Kalenderdatum** (Europe/Berlin),
  nicht UTC — relevant bei Käufen/Verkäufen um Mitternacht bzw. am Jahreswechsel
- Unterstützte Broker: **21bitcoin, Bison, Swissquote, Strike, Pocket, Bisq**; weitere Börsen über einen
  **CoinTracking- oder Blockpit-Export** (Sammelimport, Format noch nicht an echten Exporten bestätigt — der Report warnt)
- Unterstützte Wallets: **BitBox** (alle Wallet-CSVs werden automatisch eingelesen); dazu **Sparrow, Electrum, Trezor Suite
  und Ledger Wallet (früher Ledger Live)** (`wallets/`, Format aus dem Quellcode der Programme, noch nicht an echten Exporten
  bestätigt — der Report warnt). Andere Hardware-Wallets (z. B. Coldcard, Jade, SeedSigner) über den Export von Sparrow;
  Coldcard und Jade auch über Electrum
- **noKYC-Käufe** via Bisq-CSV-Direktimport (`Broker/bisq.csv`) oder manuell via `manual_buys.csv`
- **noKYC strikt getrennt** — erscheint nie in `steuerreport_*.txt` oder `steuernachweis_*.txt`, sondern nur in der separaten `nokyc_intern_*.txt` (mit Warnhinweis)
- **Private Verkäufe** und Zahlungen mit Bitcoin via `manual_sales.csv`
- Historische Wechselkurse für USD/CHF-Käufe (Swissquote, Pocket): EZB-Referenzkurse,
  gebündelt unter `src/data/ecb_eur_daily.csv` — das Tool braucht keine Internetverbindung
- Formaler Steuernachweis für Steuerberater und Finanzamt (`--nachweis`)
- CSV-Export für Excel (`--csv`)
- Mehrere Datenverzeichnisse möglich (`--data-dir`) — praktisch für getrennte Portfolios

## Schnellstart

Voraussetzung: Python 3.10 oder neuer.

```bash
# Einmalig einrichten
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # Mac/Linux
# .venv\Scripts\pip install -r requirements.txt  # Windows

# Datenordner anlegen (einmalig — werden nie committed, siehe .gitignore)
mkdir -p bitbox Broker

# Eigene CSV-Dateien ablegen:
# bitbox/*.csv           ← BitBox-Exporte
# Broker/*.csv           ← Broker-Exporte
# Broker/bisq.csv        ← optional: Bisq-Export (direkt aus Bisq exportieren)
# manual_buys.csv        ← optional: noKYC-Käufe manuell (Robosats, P2P, Bargeld)
# manual_sales.csv       ← optional: private Verkäufe, Zahlungen mit Bitcoin

# Report für ein Jahr
.venv/bin/python src/main.py --year 2024       # Mac/Linux
# .venv\Scripts\python src/main.py --year 2024  # Windows

# Alle Jahre
.venv/bin/python src/main.py --all

# Mit CSV-Export und formalem Nachweis
.venv/bin/python src/main.py --year 2024 --csv --nachweis
```

## Beispieldaten

Im Ordner `examples/` liegen fiktive Testdaten für die sechs Broker mit eigenem Parser, zwei BitBox-Wallets und die
manuellen Tabellen. Für Sparrow, Electrum, Trezor Suite, Ledger Wallet und CoinTracking/Blockpit gibt es keine Beispieldaten.

```bash
.venv/bin/python src/main.py --data-dir examples/ --all
```

## Web-Version im Browser (frei)

Wer kein Terminal nutzen will: **https://api.alien-investor.org/steuertool/** — dieselbe
Engine läuft dort unverändert per Pyodide (Python in WebAssembly) im Browser. CSV-Dateien
werden nie hochgeladen, es gibt keinen Account und keine Bezahlschranke. Broker werden am
Dateiinhalt erkannt, ZIPs werden entpackt, alle Reports kommen als ein ZIP.

Offen gesagt: die Web-Version lädt den Code bei jedem Aufruf vom Server. Wer das nicht
möchte, nimmt die App (Android, Linux-Desktop) oder das CLI aus diesem Repo (oder baut die
Web-Version selbst, siehe `web/`).

Lokal bauen und testen: `cd web && ./vendor-setup.sh && ./build.sh`, dann
`python3 -m http.server 8741 --directory dist` und `http://localhost:8741/` öffnen.

## Android-App (frei)

Dieselbe Oberfläche und dieselbe Engine als App, ohne Internet-Berechtigung: Pyodide, Rechenkern und Kurstabellen sind
eingebaut. Im Manifest steht nur die von AndroidX erzeugte app-eigene Signatur-Berechtigung, die nichts freigibt.
Screenshots sind gesperrt, App-Daten werden nicht gesichert. CSVs und ZIPs kommen über die Dateiauswahl herein, Reports gehen
über den Android-Speichern-Dialog hinaus. Anleitung in der App über den „?“-Knopf.

Bewusst **nicht im Google Play Store**. Verteilung über signierte Releases von der eigenen Download-Adresse
[api.alien-investor.org/downloads/steuertool/](https://api.alien-investor.org/downloads/steuertool/) und im [Zap Store](https://zapstore.dev).
Jedes Release liegt zusätzlich als Spiegel hier auf [GitHub](https://github.com/Alien-Investor/btc-steuertool/releases).
Empfohlen über **[Obtainium](https://github.com/ImranR98/Obtainium)**, in Obtainium **„App hinzufügen“**:

1. **„Quell-URL der App“**:
   ```
   https://api.alien-investor.org/downloads/steuertool/
   ```
2. Unter **„Zusatzoptionen für HTML“** → **„Versionsextraktion per RegEx“**:
   ```
   btc-steuertool-([0-9]+(\.[0-9]+)+)\.apk$
   ```
3. **„Zu verwendende Gruppe abgleichen“**: `$1`
4. **„Expected signing certificate hashes“** (so heißt es auch in der deutschen Fassung):
   ```
   26:C5:E0:94:A8:B7:65:0C:A6:65:01:4D:0C:3A:8B:A6:82:B1:7C:05:F5:3C:6C:DE:F0:55:D0:7C:E9:84:BF:0B
   ```
5. Mit dem **„+“** hinzufügen → **Installieren**. Updates meldet Obtainium automatisch.

Die RegEx braucht Obtainium, um auf einer Download-Seite die Versionsnummer aus dem Dateinamen zu lesen; ohne sie kann es die
installierte Version nicht vergleichen. Der Zertifikats-Hash ist eine harte Sperre: Eine APK mit anderem Schlüssel installiert Obtainium nicht.
Zum Kopieren und mit „In Obtainium öffnen“ (alles vorbelegt): [Obtainium-Blatt auf der Website](https://alien-investor.org/btc-steuertool.html#obtainium).

**Ohne Obtainium:** [Download-Seite](https://api.alien-investor.org/downloads/steuertool/) → `.apk` laden und installieren.

**Signatur-Fingerprint** (SHA-256 des Signatur-Zertifikats, über alle Versionen gleich — mit
[AppVerifier](https://github.com/soupslurpr/AppVerifier) prüfen):
```
AppVerifier (mit Doppelpunkten):
26:C5:E0:94:A8:B7:65:0C:A6:65:01:4D:0C:3A:8B:A6:82:B1:7C:05:F5:3C:6C:DE:F0:55:D0:7C:E9:84:BF:0B

Plain SHA-256 (apksigner):
26c5e094a8b7650ca665014d0c3a8ba682b17c05f53c6cdef055d07ce984bf0b
```

Selbst bauen: `mobile/build-apk.sh` (Details und Sicherheitsregeln in `mobile/MOBILE-INVARIANTEN.md`).

## Linux-Desktop-App (Flatpak, frei)

Dieselbe Oberfläche und dieselbe Engine als App, die nach der Installation **nichts mehr nachlädt**:
Pyodide, Rechenkern und Kurstabellen sind eingebaut. Das Flatpak hat **kein Netz** (`--share=network`
fehlt) und **keinen Dateisystem-Zugriff** — CSVs kommen über den Datei-Dialog oder per Drag&Drop
herein, Reports gehen über den Speichern-Dialog hinaus. Anleitung in der App über den „?“-Knopf.

Download: Bundle `btc-steuertool-<Version>-linux-x86_64.flatpak` mit `SHA256SUMS` und GPG-Signatur `SHA256SUMS.asc`
aus den [GitHub-Releases](https://github.com/Alien-Investor/btc-steuertool/releases) bzw. unter
https://api.alien-investor.org/downloads/steuertool/. Signiert ist die Prüfsumme mit dem Release-Schlüssel von Alien Investor
([alien-investor-release-key.asc](alien-investor-release-key.asc), auch auf alien-investor.org),
Fingerabdruck `100F 9E25 BFAE A807 DBC3  57D7 50C0 D785 83BF CB81`.

```bash
gpg --import alien-investor-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
flatpak install --user btc-steuertool-*-linux-x86_64.flatpak   # Laufzeit kommt von Flathub
flatpak run org.alieninvestor.steuertool
```

Update: alte Version deinstallieren (`flatpak uninstall --user org.alieninvestor.steuertool`), neue
installieren — die App speichert keine Steuerdaten, nur Sprache und Darstellung. Selbst bauen: `desktop/build-desktop.sh`
(Details und Sicherheitsregeln in `desktop/DESKTOP-INVARIANTEN.md`).

## Datenschutz

Eigene CSV-Dateien enthalten sensible Finanzdaten. Die Ordner `bitbox/`, `Broker/`
sowie die Dateien `manual_buys.csv` und `manual_sales.csv` sind in `.gitignore`
eingetragen und werden nie versehentlich committed.

## Steuerrechtliche Grundlagen

- Methode: FiFo (First In, First Out), walletbezogen (BMF-Schreiben vom 06.03.2025, Rn. 61 f.):
  jede Wallet ist ein eigener Bestand, jedes Börsenkonto behandelt das Tool als eigene Wallet.
  Die offiziellen Dokumente nennen BitBox-Wallets nur neutral („BitBox-Wallet“, bei mehreren
  „BitBox-Wallet 1“, „BitBox-Wallet 2“ …)
- Haltefrist: Gewinne sind steuerfrei, wenn zwischen Anschaffung und Veräußerung mehr als
  ein Jahr liegt (§ 23 Abs. 1 Satz 1 Nr. 2 EStG i.V.m. §§ 187 Abs. 1, 188 Abs. 2 BGB)
- Freigrenze: 600 EUR (bis 2023) / 1.000 EUR (ab 2024) — steuerfrei nur, wenn der
  Gesamtgewinn im Kalenderjahr **weniger** als die Grenze beträgt (§ 23 Abs. 3 EStG);
  ab exakt der Grenze ist der volle Betrag steuerpflichtig. Die Freigrenze gilt für
  alle privaten Veräußerungsgeschäfte eines Jahres zusammen, nicht nur für Bitcoin
- Überträge zwischen eigenen Wallets/Konten: der übertragene Bestand ist steuerlich neutral; die
  abgebende Wallet gibt ihre zuerst angeschafften Einheiten ab, Anschaffungsdatum und -kosten
  gehen unverändert in die empfangende Wallet über (Auslegung — das BMF-Schreiben regelt die
  Zuordnung beim Übertrag nicht ausdrücklich, vgl. Rn. 62, 90, 103). Ein Abgang ohne erkennbaren Eingang
  gilt als Übertrag in eine nicht eingelesene eigene Wallet und wird gemeldet
- In Bitcoin entrichtete Gebühren (Netzwerk-/Auszahlungsgebühren, auch beim Übertrag
  zwischen eigenen Wallets): Veräußerung des Gebührenanteils zum Tagesschlusskurs
  (BMF-Schreiben vom 06.03.2025, Rn. 33, 54, 60) — Gewinn zählt in die Freigrenze,
  die Menge verlässt den Bestand. Kursquelle: gebündelte Tabelle
  `src/data/btc_eur_daily.csv` (Bitstamp BTC/EUR, offline, aktualisieren mit
  `python tools/update_btc_prices.py`)
- Schenkungen/Spenden (Notiz in der BitBoxApp bzw. Label in Sparrow, Electrum oder Trezor
  Suite enthält z.B. „Spende" oder „Schenkung"): keine Veräußerung, aber Bestandsabgang;
  Anschaffungsdaten werden für den Empfänger ausgewiesen (§ 23 Abs. 1 Satz 3 EStG)

## Unterstützung

Wenn dir das Tool hilft, freue ich mich über eine kleine Spende:
👉 [alien-investor.org/spenden.html](https://alien-investor.org/spenden.html)

## Disclaimer

Dieses Tool ersetzt keine Steuerberatung. Die Ergebnisse sollten vor der
Abgabe der Steuererklärung von einem Steuerberater geprüft werden.

## Lizenz

MIT
