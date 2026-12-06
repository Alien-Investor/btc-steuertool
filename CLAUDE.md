# BTC Steuertool — Projektbeschreibung

## Projektziel
CLI-Tool das aus CSV-Exporten von BitBox-Hardware-Wallets und Broker-Konten steuerlich
relevante Jahresberichte für das deutsche Finanzamt erstellt. Dieselbe Engine läuft
unverändert als freie Web-Version (`web/`, Pyodide im Browser) — siehe Abschnitt
„Web-Version“.

Alle BTC werden in Selbstverwahrung gehalten (BitBox). Käufe laufen über einen oder
mehrere Broker. Die BitBox-CSVs dokumentieren die Überträge zwischen Wallets und Börsen.

---

## Steuerrechtliche Grundlagen (Deutschland, Privatanleger)

- **Methode:** FiFo (First In, First Out), **walletbezogen** (BMF 06.03.2025 Rn. 61 f.): jede Wallet
  bzw. jedes Börsenkonto ist ein eigener Bestand; bei Überträgen zwischen eigenen Wallets wandern
  Anschaffungsdatum und -kosten mit (Abschnitt „Walletbezogenes FiFo“)
- **Haltefrist:** Gewinne aus BTC-Veräußerungen sind **steuerfrei**, wenn zwischen Anschaffung
  und Veräußerung mehr als ein Jahr liegt (§ 23 Abs. 1 S. 1 Nr. 2 EStG, §§ 187 Abs. 1, 188 Abs. 2 BGB)
- **Freigrenze private Veräußerungsgeschäfte:**
  - bis einschließlich 2023: **600 EUR** pro Jahr
  - ab 2024: **1.000 EUR** pro Jahr
  - Bei Überschreitung: der **gesamte** steuerpflichtige Gewinn ist zu versteuern
- **Anschaffungskosten eines Lots:** `(eur_kaufpreis + kaufgebühren_eur) / btc_menge`
- **Veräußerungserlös:** `eur_verkaufspreis - verkaufsgebühren_eur`
- **Überträge zwischen eigenen Wallets/Konten:** der übertragene Bestand ist kein steuerpflichtiger Vorgang
- **In BTC entrichtete Gebühren (On-Chain-Fee, Auszahlungsgebühr, Bisq-Handelsgebühr):**
  Veräußerung des Gebührenanteils zum Tagesschlusskurs (BMF 06.03.2025 Rn. 33/54/60/91),
  FiFo-Lot wird verbraucht, Gewinn zählt in die Freigrenze (H8, 15.08.2026). Kurs aus
  `src/data/btc_eur_daily.csv` (Bitstamp, offline; `tools/update_btc_prices.py`).
  Ohne Kurs: Abgang gebucht, Gewinn „nicht ermittelt" + Warnung — nie stillschweigend.
- **Schenkung/Spende (`GIFT_OUT`):** keine Veräußerung, aber Bestandsabgang; Erkennung am
  Wort in der BitBox-Notiz (`bitbox.is_gift_note`, ohne Gutschein/Gift Card/Verneinung — `_NOT_GIFT`), Report weist Anschaffungsdaten aus
  (§ 23 Abs. 1 S. 3 EStG). `sent_to_yourself` mit Gebühr → TRANSFER_OUT mit Menge 0, nur Fee.
- **Sonstige Kryptowährungen (ETH etc.):** werden ignoriert — nur BTC relevant

---

## Datenquellen (Parser)

Spalten, Datumsformate, Encoding und relevante Transaktionstypen je Quelle: **`docs/DATENFORMATE.md`** — vor jeder
Parser-Arbeit lesen (dort auch das Beispiel des Text-Reports). Quellen: BitBox (`bitbox/*.csv`, `bitbox/nokyc/`), 21bitcoin,
Bison, Swissquote (Windows-1252, USD/CHF), Bisq (noKYC, Export DE oder EN), Strike, Pocket (CHF/USD), Sammelimport
CoinTracking/Blockpit (`sammelimport.py`, Konto = Wallet, Format unbestätigt → Warnung im Report), Wallet-Software Sparrow/Electrum/
Trezor Suite/Ledger Wallet (`wallets/`, `wallets/nokyc/`, `wallet_export.py` erkennt das Programm an der Kopfzeile, Format aus dem Quellcode
unbestätigt → Warnung; Quelle `<art>:<Dateiname>`, Ledger je Konto), `manual_buys.csv`, `manual_sales.csv`.
Neuer Parser = `src/parsers/` + Erkennung in der GUI (Broker-Sniffing, `BLOCKING_TYPES`) + Beispieldaten in `examples/` + Golden-Test.
Jeder Parser liest über `parsers.read_rows(..., required=...)`, Zahlen über `parsers.amount`/`parse_amount`, ISO-Zeiten über
`parse_iso_datetime` (Audit 03.10.2026: `row.get(...)` ohne Pflichtspaltenprüfung verlor ganze Dateien still). Harte Fehler nennen
Datei und Zeile; `main._parse_file` setzt den Dateibezug nach.

## noKYC-Logik (Bisq + manual_buys + bitbox/nokyc/)

`Transaction.no_kyc` und `Lot.no_kyc` seit 2026-06-02 im Modell.
- `manual_buys.csv` hat optionale Spalte `kyc` (seit 2026-06-06): `ja`/`1`/`true` →
  KYC-Kauf (Broker ohne eigenen Parser, z.B. Coinbase) → KYC-Pool + Finanzamt-Report.
  Leer/fehlend → noKYC (Standard, abwärtskompatibel).
- **KYC und noKYC strikt getrennt:** Töpfe je (Klasse, Wallet); KYC-Vorgänge sehen nie noKYC-Lots,
  Überträge zwischen den Klassen werden nie verbunden. Kommt ein noKYC-Kauf/-Abgang in einer
  KYC-Wallet an → harter Abbruch (stünde sonst mit Datum/Betrag im Nachweis).
- `TaxReport` filtert `no_kyc=True` aus offiziellen Käufen, Verkäufen und Lots heraus
- Separate Datei `nokyc_intern_YYYY.txt` zeigt noKYC-Käufe, -Verkäufe (mit FiFo-Zuordnung
  und Haltefrist), Wallet-Aktivität (`bitbox/nokyc/`) und verbleibende Bestände
- **Freigrenze KYC + noKYC nur in `nokyc_intern` (v1.7, `TaxReport._combined_tax_section`):** Abschnitt STEUERERKLÄRUNG mit
  gemeinsamer Summe, Freigrenze und Anlage-SO-Aussage. Steuerreport und Nachweis bekommen keinen Hinweis darauf (er stünde
  nur bei noKYC-Daten da = Ein-Weg-Indikator); ihr „Anlage SO: NEIN … sofern keine weiteren Veräußerungsgeschäfte“ bleibt.
- Neue noKYC-Quellen: einfach `no_kyc=True` im Parser setzen — Rest automatisch


## Historische Wechselkurse (Swissquote/Pocket USD/CHF) — offline seit 02.10.2026

- **Kein Netzcode im Tool.** Quelle: `src/data/ecb_eur_daily.csv` (EZB-Referenzkurse USD/CHF
  je 1 EUR, wie veröffentlicht, seit 2010). Aktualisieren nur durch den Autor:
  `python tools/update_fx_rates.py` (hängt an, ändert nie vorhandene Zeilen).
- Nachschlagen immer mit dem deutschen Kalendertag `de_date(date)`, nie `date.date()` (Pocket lag bis v1.7 auf dem UTC-Datum).
- Wochenende/Feiertag → letzter veröffentlichter Kurs davor. Datum nach Tabellenende →
  `RuntimeError` mit Erklärung, nie stiller Altkurs.
- Umrechnung `1/Referenzkurs`, 5 signifikante Stellen, `normalize()` — exakt die Werte der
  früheren frankfurter-API (Stichproben + `tests/test_golden.py`), alte Reports bleiben byte-gleich.
- `fx_cache.json` im Datenverzeichnis ist nur noch manueller Override (wird nie geschrieben).
- Wurde ein Tabellenkurs benutzt, nennt der Steuernachweis unter „Datenquellen" EZB + Datenstand.
- `requests` und `pandas` sind keine Abhängigkeiten mehr (pandas wurde nie importiert);
  das Tool läuft mit der Standardbibliothek. `requests` brauchen nur die `tools/`-Skripte.

## Tests

`python -m unittest discover tests` — Golden-Snapshot (`tests/golden/`, examples mit
`--all --nachweis --csv`, byte-genau bis auf „Erstellt am") + FX-Regeln + „kein Netzcode in src/"
+ `tests/test_audit_run1.py` (offizielle Dokumente ohne „noKYC"/„P2P", Schenkungs-Erkennung, Warnjahr, fx_cache-Prüfung)
+ `tests/test_wallet_exporte.py` (Sparrow/Electrum/Trezor/Ledger, Fixtures `tests/fixtures/`)
+ `tests/test_wallet_fifo.py` (Zuordnung, Engine, Reports-Datenschutz, Audit-Regressionen, **Mengenbilanz** auf
examples + 300 Zufallsabläufen: gekauft = Bestand + verbraucht je Klasse).
Gewollte Report-Änderung: `python tests/test_golden.py --update`, Diff im Commit begründen.

---

## Web-Version (`web/`) — seit 02.10.2026 frei, kein Fork der Engine

`web/index.html` (GUI, Broker-Sniffing, ZIP-Entpacker, DE/EN-i18n) + `web/worker.js`
(Pyodide 0.26.4 im Web-Worker, lädt `src/` 1:1 ins WASM-Dateisystem). `web/build.sh` baut
`web/dist/` (kopiert `../src`, `../examples`, `vendor/`, erzeugt `beispieldaten.zip`).
`web/vendor-setup.sh` holt Pyodide + tzdata-Wheel + Fonts mit SHA-256-Prüfung (nicht
versioniert, ~15 MB). Reports bleiben deutsch (Finanzamt-Dokumente), die UI ist zweisprachig.

Regeln:
- **Engine nie in JS nachbauen** — `src/` ist die einzige Implementierung; die GUI bekommt
  `internal_reports`, `report_years()` usw. aus dem Python-Bootstrap, sie leitet nichts neu her.
- CSVs als Bytes ins Pyodide-FS schreiben (Swissquote = Windows-1252). `tzdata` muss geladen
  bleiben (Steuernachweis nutzt Europe/Berlin). `import zoneinfo` im Worker-Init vorziehen.
- Pyodide erst bei Nutzungsabsicht laden (Mobile), Desktop darf eager vorwärmen. Nie den
  WASM-Compile an einen Tap hängen, auf den der Nutzer wartet (Datei-Picker).
- Kein `accept`-Attribut am File-Input (GrapheneOS-Picker grayt sonst CSVs aus).
- Neon-Scrollbalken (`::-webkit-scrollbar`) nur unter `@media (hover:hover) and (pointer:fine)` — Touch (APK) behält den
  System-Overlay-Balken (v1.5, Kit `app-theme.css`). Messung in `web/test_audit.py` ohne `--hide-scrollbars`, echte Hülle in `harness.cjs`.
- Nicht erkannte Dateien sperren die Berechnung; `BLOCKING_TYPES` ist die einzige Liste.
- Symbole (seit v1.7): Das Inline-Skript im `<head>` ersetzt `→ ← ✓ ✕ ✗ ⚠ ⬇ ⬡` beim Anzeigen durch SVG (Muster `icons.js` der
  Live-Tools), CSS-`content` nur als SVG-Maske. Neues Symbol dort eintragen; in `<option>`, `title` und `<title>` keine Symbole.
- Bug-Report ohne Dateinamen und ohne URL. Support nur Technik/Format, nie Steuerfragen. Die optionale Diagnose schwärzt
  ausschließlich `src/diagnose.py` (Python, eine Stelle; GUI liefert nur Rohangaben, noKYC-fähige Typen nur gezählt;
  erste Zeile unbekannter Dateien nur als Struktur über eine Positivliste von Spaltenwörtern; Meldungen nur mit Wörtern
  aus den eigenen Meldungsvorlagen (Texte in raise/warn* und Variablen template/hint/…_TEXT in src/, nie Docstrings),
  Zitate ganz geschwärzt, „Gelesen:“ nur als Struktur, Namen aus `parsers.seen_names` auch bei Abbruch; Abbrüche als
  `parsers.PrivateError` → nur ein allgemeiner Satz; der Bootstrap gibt Fehler als Daten zurück, nicht als Exception);
  Leck-Tests `tests/test_diagnose.py` + `web/test_audit.py`. „Log speichern“ = volles Log, nur intern.
- Tests: `python3 -m http.server 8741 --directory web/dist` + `python3 web/test_gui.py`
  (Referenz: CLI `--all --nachweis --csv --data-dir` auf eine examples-Kopie unter
  `$STEUERTOOL_TEST_TMP/poc-ref/examples`, Reports müssen byte-gleich sein) + `python3 web/test_lang.py` + `python3 web/test_audit.py`.
  `STEUERTOOL_TEST_TMP` (Standard `/tmp`) aufs Sitzungs-Scratchpad setzen — der Wächter sperrt Schreiben unter `/tmp/poc-ref`.
  Playwright-Chromium: `python3 -m playwright install chromium` (nach geleertem `~/.cache` erneut).

---

## Desktop-App (`desktop/`, Flatpak `org.alieninvestor.steuertool`) — seit 02.10.2026

Electron-Hülle nach Alien-Pass-Muster, lädt `web/dist` unverändert über `app://steuertool`. Kein Netz, kein Dateisystem,
Brücke nur `saveFile`, Weiche `DESK` in `web/index.html`. **Vor jeder Änderung `desktop/DESKTOP-INVARIANTEN.md` lesen.**
- Bauen: `desktop/build-desktop.sh` (Electron-Hash, Fuses, Rechte-Endkontrolle vor + nach Installation, Bundle + `SHA256SUMS`).
- Testen: `node desktop/verify-desktop.mjs` (echte Hülle, Reports byte-gleich zur CLI) — braucht einmal den Build (Electron-Cache).
- Version: `VERSION` (`VERSION_NAME`, `DESKTOP_REV` nur für reinen Electron-Neubau). Kurstabellen-Update im Januar = neues Release.
  `web/build.sh` schreibt `VERSION_NAME` und das Datum des letzten Commits in `dist/index.html` (Platzhalter `__APP_VERSION__`/`__WEB_STAND__`,
  Anzeige im Fuß: Apps „v1.5“, Web „Web · Stand …“) — nie von Hand in index.html eintragen.
- Handbuch („?“) liegt offline in `web/index.html` (`help-de`/`help-en`) — eine Quelle für Web, Desktop und APK. Inhaltliche
  Änderungen dort brauchen einen Faktencheck (öffentlich).

## Android-App (`mobile/`, Capacitor 6.2.2, `org.alieninvestor.steuertool`) — seit 02.10.2026

Capacitor-Hülle nach Alien-Pass-Muster, enthält `web/dist` unverändert. Keine Berechtigung (auch kein INTERNET), FLAG_SECURE, kein Backup,
Brücke nur `SaveFile` (Android-Speichern-Dialog), Weiche `DROID` in `web/index.html`. **Vor jeder Änderung `mobile/MOBILE-INVARIANTEN.md` lesen.**
- Bauen: `mobile/build-apk.sh` (Capacitor-Pin, Härtung, Signatur, Endkontrolle an der fertigen APK). `mobile/android/` ist generiert.
- Link-Liste und CSP liest die APK aus `desktop/main.js` — eine Quelle für beide Hüllen.
- Gemeinsamer App-Kopf (Flatpak + APK, `html.app`): Sprache links, „?“ rechts wie die anderen Alien-Apps, Darstellung im Fuß.
- `VERSION_CODE` in `VERSION` je Release hochzählen.

## Release (Flatpak + APK gemeinsam, seit v1.0 am 02.10.2026)

**Stand:** v1.6 (Kurstabellen bis 06.11.2026, Bug-Dialog, Härtungen aus Alien Pass v1.23; Electron 44.7.2) veröffentlicht 07.11.2026: Tag `v1.6` = `e22e3da`,
GitHub, Download-Seite, Zap Store `@1.6` (Relay geprüft), Web, Website (DE/EN); 1.5 vom Server gelöscht. Gerätetest APK und Flatpak je 20/20 Reports byte-gleich zur CLI (großer Datensatz `gross/`).
Trockenproben der Release-Sperre jetzt `bash ~/security-audit-skill/btc-steuertool-public/run-3/sperre/alle.sh` (datumsunabhängig, Version im Pfad).
Tutorial-Video v1.6 `QhgFL80ktZI` (07.11.2026) ist auf `steuertool-guide.html` eingebettet, die Seite ist jetzt die schlanke Video-Seite (das „?“-Handbuch
bleibt die einzige ausführliche Textquelle). Offene Befunde aus den Faktenchecks zum Video (Handbuch-Wortlaut DE/EN, README, Hinweisleiste,
Website-Seiten) liegen in `youtube-videos-automatik/btc-steuertool-guide/_befunde_handbuch.md` — nächster Schritt: Handbuch-Durchgang in eigener
Sitzung mit einem Faktencheck. Im Januar v1.7 mit den Kurstabellen bis 31.12. Schlanker Steuernachweis, gemeinsame Freigrenze in `nokyc_intern`
und Pocket-Kurs nach deutschem Kalendertag sind seit 27.11.2026 fertig (CHANGELOG „v1.7 — in Arbeit“, Datum beim Release setzen).
**Vorgemerkte Querfunde aus Schwester-Audits stehen NUR in der lokalen `QUERFUNDE.md` (gitignoriert).** Diese CLAUDE.md ist öffentlich (GitHub) — offene Schwächen des Release-Wegs gehören nie hierher.
Diese Datei (22 KB) beim nächsten Mal unter den Richtwert bringen (Umbau mit Nutzer abgestimmt, Wortlaut beim Auslagern unverändert). Nächster Desktop-Neubau gemeinsam mit Alien Pass, Alien Notes und Sachwert-Tresor auf Electron 46 im Februar 2027, spätestens 2027-02-28
(Electron 44 EOL 2027-03-02, vorläufig; Entscheidung Nutzer 09.11.2026, im Security-Monitor vorgemerkt).

Skill `app-release` (Abschnitt „Besonderheiten BTC Steuertool“). Kurz: Tests + Gerätetest mit großem Datensatz → `CHANGELOG.md` →
Commit/Push → `desktop/build-desktop.sh`, `mobile/build-apk.sh` → Nutzer signiert `SHA256SUMS` → Tag pushen → `./make-release.sh`
(GitHub-Release + `api.alien-investor.org/downloads/steuertool/`, Download-Seite mit genau einem APK-Link) → Nutzer: `publish-zapstore.sh`
→ Website (`btc-steuertool.html` DE/EN, `apps.html`) mit Faktencheck. Store-Screenshots: `mobile/shot-store.py`.
**Release-Sperre (seit v1.5, Vorlage Alien Pass v1.22 / Alien Notes v1.14):** Beide Builds löschen zuerst ihre Prüfdatei und schreiben sie nur
nach bestandener Endkontrolle (`mobile/build/release/*.apk.ok`, `desktop/build/release/bundle.ok`: Hash, Quellen-Summen; Bundle auch Electron-Pin).
`make-release.sh` prüft Kopien: Hash, Release-Zertifikat, App-ID/Version, VERSION = Tag, Quellen = Tag (Liste in `release-quellen.sh`, genau die
Dateien laut Tag), APK-Inhalt (Engine, Beispiel-ZIP je Eintrag, `index.html`) = Tag, GitHub-Tag = lokal, Release-Notiz aus dem Tag ohne Platzhalter.
Darum **erst committen, dann aus genau diesem Stand bauen, der Tag kommt auf diesen Commit**; jede Änderung an einer Quelle danach = neu bauen
(ein Commit nur an `CHANGELOG.md`/Doku nicht, sofern am selben Tag — `index.html` trägt das Datum des letzten Commits). `./make-release.sh --pruefen` fährt die
Sperre ohne Upload. Neue Quelle, die in APK/Bundle eingeht (Skript, Hülle): in `release-quellen.sh` eintragen. Nicht versionierte Eingänge
sind über Listen gebunden: `web/vendor.sha256` (schreibt `vendor-setup.sh`, prüft `web/build.sh`; Änderung nur bewusst committen),
`mobile/apk-assets.sha256` (Capacitor-Dateien der APK, Soll aus dem npm-Tarball 6.2.2). **Beide Builds laufen in einem privaten `git worktree`
von HEAD** (`~/.cache/btc-steuertool-abbild/`, nur bei sauberem Arbeitsbaum; Ergebnis wird zurückkopiert) — parallele Sitzungen, die Dateien ändern
und zurückstellen („git stash … pop“), wirken so nicht mehr hinein (Audit R2). Dort frisch: `npm ci` + Abgleich mit der Lock, `android/` neu,
`capacitor.config.ts/.js`, `.npmrc`, `.prebuild-installrc`, `npm-shrinkwrap.json` (mobile/, desktop/) brechen ab. Vor dem Abbild stoppen nicht versionierte
Eingänge und Reste abgebrochener Läufe (`abbild_vorpruefung`, gibt fertige Befehle aus, löscht nie selbst); `STEUERTOOL_IM_ABBILD=1` gilt nur im Abbild,
die APK ohne Git bricht ab, ein Desktop-Selbstbau ohne Git bekommt keine `bundle.ok`. Das Bundle prüft die Builder-Ausgabe gegen die Quellen.
**APK-Endkontrolle `mobile/apk-bytecode.sh` (v1.6):** Regeln (FLAG_SECURE auf `getWindow()` ohne Sprung, beide Plugins vor `super.onCreate`, Fenster-Positivliste,
keine Reflection, Annotationen, eine Activity, keine npm-Plugins, Capacitor-Konfiguration als exakte Schlüsselmenge) und App-Code **wörtlich** gegen
`mobile/apk-bytecode.pin`. Eine gewollte Änderung (Vorlage in `patch-hardening.mjs`, MAIL/CSP in `desktop/main.js`, D8/AGP/Capacitor) bricht den Build ab:
`diff mobile/apk-bytecode.pin mobile/build/apk-bytecode.ist` ansehen, bewusst übernehmen, im Commit begründen. Fertige APK prüfen: `bash mobile/apk-bytecode.sh <apk>`.
Signatur: `gpgv` mit dem Schlüssel aus dem Tag in eigenem Wegwerf-Home (GOODSIG + VALIDSIG-Hauptschlüssel, kein Widerruf, abgelaufen mit eigener Meldung).
Der Release-Schlüssel läuft am 21.09.2028 ab: nach einer Verlängerung `alien-investor-release-key.asc` in allen vier Repos neu exportieren und mit dem
nächsten Tag ausliefern. Release-Notiz: keine eckigen Klammern (auch Kästchen/Links), kein `<Wort>`, kein Codeblock, Abschnitt endet an `## vX.Y`.
`make-release.sh` lädt die Prüffunktionen aus dem Tag. **Kein `-rN`-Release:** ein Electron-Wechsel geht nur mit einem regulären Release raus, für
einen reinen Desktop-Neubau gibt es keinen geprüften Weg (Querfund Alien Pass v1.23 c-2).
Restgrenzen (bewusst): `assets/dexopt/` nur nach Namen (ART-Profile), Flatpak-BaseApp und Gradle-Distribution/-Abhängigkeiten nicht gepinnt
(`~/.gradle`), `fonts.css` nur über `vendor.sha256`, `env.sh`/`ANDROID_HOME` ist Vertrauensanker. Trockenproben (Wegwerf-Klon, Netz gestubbt): siehe „Stand“ oben (`run-3/sperre`; bei neuer Version Pfad und Versionsnummer in einer Kopie umstellen).
**Web-Version immer mit ausrollen** (Web, Flatpak und APK zeigen denselben Stand): `web/build.sh`, dann
`rsync -a --no-o --no-g --chmod=D755,F644 web/dist/ root@api.alien-investor.org:/var/www/alien-investor/html/steuertool/` (vorher `-an --itemize-changes`),
danach `cmp` der Live-Dateien gegen `web/dist`. Auch nach reinen Engine- oder GUI-Fixes ohne App-Release.

## Technologie-Stack

- **Python 3.10+**
- Nur Standardbibliothek (`csv` fürs Parsing)
- `decimal.Decimal` — **alle** Finanzberechnungen (NIEMALS `float` für Geldbeträge!)
- Keine Datenbank, kein Web-Framework

---

## Architektur und Transaktionsmodell

Verzeichnisbaum und `Transaction`-Dataclass (`models.py`): **`docs/ARCHITEKTUR.md`** — vor Arbeit am Modell
oder an der Modulaufteilung lesen. Neues Modul oder neues Feld: dort nachziehen.

---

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

## Walletbezogenes FiFo (seit 10/2026) — Regeln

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
- **Datenschutz:** offizielle Dokumente nennen Wallets in Selbstverwahrung nur nach Art, „BitBox-Wallet (n)“, „Sparrow-Wallet (n)“
  (`models.WALLET_KINDS`/`own_wallet`, nur KYC gezählt; neue Wallet-Software dort eintragen, nie `startswith("bitbox:")` prüfen),
  Echtnamen nur in `wallet_abgleich_intern`. Fehlermeldungen nennen nur Wallets derselben Klasse.
- **Steuernachweis = nur was das Jahr trägt (v1.7, Anlage SO, BMF Rn. 90/102):** Abgänge des Jahres (auch steuerfreie, ab 2026
  bekommt das BZSt die Verkaufssummen von EU-Anbietern, KStTG), Umbuchungen nur auf dem Weg der abgegebenen Lots (`wallet_report.disposal_moves`,
  jahresübergreifend), „Datenquellen“ nur beteiligte Exporte. Keine Käufe, keine Zähler über alle Jahre. Die vollständige
  Übersicht für eine Anforderung (Rn. 101–104) ist der Steuerreport.
- **KYC/noKYC-Sperre (Release-Audit v1.4, zwei Runden):** gleiche TX-ID zwischen JEDEM noKYC-Abgang (auch GIFT_OUT, nur Gebühr,
  teilweise verbunden) und einem KYC-Eingang bricht ab; ohne TX-ID auch ein bis 1 % kleinerer Eingang bei unbekannter Gebühr.
  Eine Quelle (außer `manual`) in beiden Klassen bricht ab. Dedup je Quelle und Klasse. Offizielle Dokumente nur für
  `report_years(official=True)` — ein Jahr allein mit noKYC-Vorgängen verriete sich sonst durch einen leeren Report.
- **GUI-Fehler:** im `catch` von `runCalc` den Vergleich `inputVersion !== myVersion` VOR `invalidateResults()` (das zählt hoch);
  sonst erreicht kein Abbruch den Nutzer (R2-H1, bestand in v1.2–v1.3). Der Worker kürzt Python-Tracebacks auf die Meldung.
- **`mode="global"` muss die alte Rechnung exakt reproduzieren** — Änderungen an der walletbezogenen
  Logik nie in den globalen Zweig tragen (Audit-Fund: Bisq-Gebühr-Fix wirkte sonst auch dort).
- **Git:** `git add` und `git commit` immer getrennt ausführen (kombiniert sieht der OpSec-Hook ein
  leeres Staging). Seit 03.10.2026 lässt der Hook „wallet“ in Code-/Doku-Dateinamen und unter `tests/golden/`,
  `examples/` durch (`wallet_report.py`, `test_wallet_fifo.py`, `wallet_abgleich_intern_*`, `nokyc_wallet.csv`);
  gesperrt bleiben Datendateien mit „wallet“ (`bitbox/*.csv`, `*.json`) sowie Seed/Secret/Keys.

---

## CLI-Interface (`main.py`)

```bash
python src/main.py --year 2024          # Report für Steuerjahr 2024
python src/main.py --year 2024 --csv    # Zusätzlich CSV-Export nach reports/
python src/main.py --all                # Reports für alle Jahre mit Transaktionen
python src/main.py --all --csv          # Alle Jahre + CSV
python src/main.py --year 2024 --nachweis  # Formaler Steuernachweis
python src/main.py --data-dir /pfad/    # Anderes Datenverzeichnis
```

---

## Wichtige Implementierungshinweise

- Alle Datumsangaben intern als **timezone-aware datetime in UTC** speichern
- BitBox-Timestamps haben Timezone-Offset (`+01:00`, `+02:00`) → korrekt parsen
- Bison-Timestamps sind UTC → als UTC markieren
- Satoshi-Beträge **sofort** beim Parsen in BTC umrechnen: `Decimal(satoshi) / Decimal(100_000_000)`
- Bei Swissquote: mehrere Kauf-Zeilen mit gleicher `Auftrag #` → zu **einer** Transaktion zusammenfassen
- Bison-CSV: Leerzeichen nach Semikolon beim Parsen trimmen
- Original-CSV-Dateien **niemals** verändern
