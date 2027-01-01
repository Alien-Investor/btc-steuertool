# Changelog — BTC Steuertool (Apps: Linux-Desktop + Android)

Das CLI und die Web-Version haben keine eigenen Versionen; sie laufen immer auf dem Stand von `main`.
Dieses Änderungsprotokoll gilt für die App-Fassungen (Flatpak + APK), die denselben Rechenkern enthalten.

## v1.7 — 2027-01-01
- **Kurstabellen bis 31.12.2026:** BTC/EUR-Tagesschlusskurse (Bitstamp) für in BTC bezahlte Gebühren und EZB-Referenzkurse für USD und
  CHF, beide vorher bis 06.11.2026. Damit decken sie das ganze Steuerjahr 2026 ab. In BTC bezahlte Gebühren vom 07.11. bis 31.12.2026
  werden jetzt bewertet statt als „nicht ermittelt“ gemeldet. Käufe und Verkäufe in USD oder CHF aus dieser Zeit (z. B. Swissquote,
  Pocket) werden jetzt umgerechnet; vorher brach die Berechnung dort mit einem Hinweis ab.
- **Schlankerer Steuernachweis:** Der Nachweis enthält nur noch, was das Steuerjahr betrifft: alle Veräußerungen (auch
  steuerfreie), Gebühren in Bitcoin, Schenkungen und die Umbuchungen, über die die dabei abgegebenen Bitcoin in die abgebende
  Wallet kamen, jetzt auch aus Vorjahren und mit der abgegebenen Menge statt des ganzen Übertrags. Die Liste der Käufe des Jahres, Umbuchungen ohne Bezug zu einem Abgang und die Zähler
  aller Vorgänge sind entfallen. KYC-Käufe, Umbuchungen und Bestände stehen weiter im Steuerreport, für den Fall, dass das
  Finanzamt Unterlagen anfordert. Unter „Datenquellen“ nennt der Nachweis nur noch die Quellen der ausgewiesenen Vorgänge. Vorher
  standen dort alle eingelesenen Konten aller Jahre, im Nachweis 2022 also auch ein Konto, das erst 2024 dazukam.
- **Anlage SO 2026, Zeile 49:** Das Formular fragt ab dem Steuerjahr 2026 auch nach den Veräußerungspreisen von Kryptowerten, die beim
  Verkauf länger als ein Jahr gehalten waren. Im Vordruck steht dazu „Nur bei Eintragungen in den Zeilen 44 bis 48“, die ELSTER-Hilfe
  bittet ohne diese Bedingung darum. Steuerreport und Steuernachweis nennen die Summe jetzt für die KYC-Bitcoin, „noKYC intern“ für KYC
  und noKYC zusammen. Andere Kryptowerte kennt die App nicht, sie kommen hinzu.
- **Freigrenze mit noKYC-Gewinnen:** Gab es im Jahr noKYC-Verkäufe oder noKYC-Gebühren in Bitcoin, rechnet die interne Datei
  „noKYC intern“ jetzt den steuerpflichtigen Gewinn aus KYC und noKYC zusammen, prüft ihn gegen die Freigrenze und sagt, ob der
  Gewinn in die Anlage SO gehört. Der Steuerreport prüft die Freigrenze weiterhin nur für KYC-Vorgänge und kann deshalb „nicht
  erreicht“ zeigen, obwohl beide zusammen darüber liegen. Dann zählt die Rechnung in „noKYC intern“. Dazu eine Summenzeile für die noKYC-Verkäufe.
- **„noKYC intern“ ehrlicher beschriftet:** „nicht ungefragt weitergeben“ statt „nicht an Steuerberater oder Finanzamt“, denn
  die Gewinne daraus gehören in die Erklärung. In einem Jahr nur mit noKYC-Vorgängen verweist der Kopf nicht mehr auf einen
  Steuerreport und Steuernachweis, die es für dieses Jahr nicht gibt.
- **Pocket: Wechselkurs nach deutschem Kalendertag.** Käufe und Verkäufe in CHF oder USD rechnet die App mit dem EZB-Kurs des
  deutschen Kalendertags um, wie bei Swissquote. Vorher galt das UTC-Datum: Ein Vorgang zwischen Mitternacht und 1 Uhr deutscher
  Zeit (Sommerzeit: 2 Uhr) bekam den Kurs des Vortags. Betroffene Beträge ändern sich um den Kursunterschied zwischen beiden Tagen.
- **Handbuch überarbeitet (DE + EN):** Steuerreport und Steuernachweis neu beschrieben, dazu was du von dir aus mitschicken musst
  und was nur auf Anforderung. Neu ist die Frage „Privat verkauft oder mit Bitcoin bezahlt?“ zur `manual_sales.csv`. Berichtigt:
  Die Exporte müssen lückenlos ab dem ersten Kauf vorliegen (vorher „einmal pro Jahr herunterladen reicht“), der Dateiname zählt in
  vier Fällen (vorher „egal“), das System-Log zeigt die Zahl der Transaktionen je Wallet und Broker und die Steuerreports
  (vorher „jede Transaktion“), und die Freigrenze gilt für KYC- und noKYC-Verkäufe zusammen. Das Handbuch sagt jetzt auch, welche
  Regeln zum walletbezogenen FiFo im BMF-Schreiben stehen und was Auslegung ist.
- **Wallet-Abgleich:** Im Kopf steht jetzt „nicht ungefragt weitergeben“ statt „nicht für Finanzamt bestimmt“, wie bei „noKYC
  intern“. Das Finanzamt kann Umbuchungen und Bestände anfordern.
- **Strengere Kontrolle vor dem Veröffentlichen:** Die fertige Android-App wird jetzt mit einem eigenen ZIP-Leser geprüft, der
  die Dateinamen so liest wie Android selbst und jeden mehrdeutigen Aufbau ablehnt. An der App ändert sich dadurch nichts.
  Auch alles außerhalb des Web-Teils (Programmcode, Ressourcen, Manifest) ist jetzt auf feste Sollwerte geprüft, und nach dem
  Hochladen werden die öffentlichen Dateien noch einmal geladen und mit den geprüften verglichen.
- **Keine verschlüsselte Bibliotheksliste mehr in der APK:** Die Android-Bauwerkzeuge von Google legen ab Werk eine Liste der
  verwendeten Programmbibliotheken in den Signaturbereich der App, verschlüsselt, sodass nur Google sie lesen kann. Sie enthielt
  keine Nutzerdaten und wurde von der App nicht gesendet. Ab dieser Version ist sie abgeschaltet.
- **CoinTracking/Blockpit mit „nokyc“ im Dateinamen** stuft die App jetzt als noKYC ein, wie bei den Wallet-Exporten und im CLI.
  Vorher galt die Datei als KYC: Wer das Auswahlfeld nicht umstellte, bekam diese Vorgänge in den Steuerreport und in den
  Steuernachweis, dort auch in Jahren ohne Abgang. In den Apps und im Web zählen bei Wallet-Exporten und Sammeldateien jetzt auch
  Schreibweisen wie „no-kyc“, „ohne KYC“ oder „KYC-frei“ und der Name des ZIP. Im CLI gelten diese Schreibweisen für Sammeldateien.
  Wallet-Exporte trennt dort weiter der Ordner (`wallets/nokyc/`, `bitbox/nokyc/`), und das CLI bricht jetzt ab, wenn eine Datei mit
  „nokyc“ im Namen im KYC-Ordner liegt.
- **noKYC-Konten in CoinTracking- und Blockpit-Dateien:** Ein Konto, dessen Name „noKYC“ oder „ohne KYC“ enthält oder eine Plattform
  anders schreibt („Robo Sats“, „Hodl-Hodl“), zählt jetzt als noKYC. Vorher stand es mit Namen und Beträgen im Steuerreport und im
  Steuernachweis, dort auch in Jahren ohne Abgang. Bisq, RoboSats und Hodl Hodl in der üblichen Schreibweise erkannte die App schon, bei
  Blockpit aber nicht im selbst vergebenen Kontonamen. Neu erkannt werden RetoSwap (Haveno), Mostro und Vexl. Das Log nennt jetzt die Konten mit übernommenen Bitcoin-Vorgängen, getrennt nach KYC
  und noKYC. Hast du solche Dateien mit v1.6 oder früher ausgewertet, erstelle die Reports neu und vergleiche sie.
- **Rückfrage, wo „noKYC“ steht, die Datei aber als KYC zählt:** Die App und die Web-Version sperren jetzt die Berechnung und fragen nach,
  wenn der Name eines Broker-Exports (21bitcoin, Bison, Swissquote, Strike, Pocket) noKYC sagt, ebenso, wenn der Name einer Verkaufstabelle
  noKYC sagt und darin die Spalte `no_kyc` fehlt oder nicht in jeder Zeile ausgefüllt ist. Das CLI bricht ab, wenn der Name
  eines 21bitcoin-, Strike- oder Pocket-Exports noKYC sagt (Bison und Swissquote haben dort feste Dateinamen). Vorher standen diese Vorgänge
  im Steuerreport. Die Berechnung bricht außerdem ab, wenn in einer KYC-Datei von Ledger ein
  Konto noKYC heißt oder in der `manual_sales.csv` die Notiz noKYC sagt und `no_kyc` leer ist.
- **Ja und Nein in den eigenen Tabellen:** In den Spalten `kyc` und `no_kyc` gelten jetzt auch „WAHR“ und „FALSCH“ aus dem deutschen Excel.
  Unbekannte Einträge lehnt das Tool ab, vorher zählten sie still als Nein.
- **Doppelt geladen, einmal als KYC und einmal als noKYC:** Enthalten zwei Exporte denselben Kauf oder Verkauf (gleiche Zeit, Menge und
  gleicher Betrag) oder denselben Abgang (gleiche Transaktions-ID und Menge), der eine als KYC und der andere als noKYC, bricht die Berechnung
  ab. Vorher standen solche Vorgänge in beiden Beständen und damit auch im Steuerreport. Das passiert zum Beispiel, wenn du dieselbe Wallet
  unter zwei Dateinamen lädst und nur eine als noKYC einstufst, oder wenn ein CoinTracking-Konto erst später einen noKYC-Namen bekam und beide
  Exporte geladen sind. Stimmen bei Wallets nur die Eingänge überein, gibt es einen internen Hinweis. `manual_buys.csv` und
  `manual_sales.csv` werden dabei nicht verglichen.
- **Hinweise unabhängig von noKYC-Daten:** Lagen noKYC-Daten dabei, fehlten im Steuerreport manchmal Hinweise zu den KYC-Daten
  (doppelte Zeilen in Sammeldateien, Ledger-Exporte ohne `Account xpub`), oder die Nummern der Ledger-Wallets waren vertauscht. Heißt ein
  KYC-Konto wie ein noKYC-Konto, kann sich deshalb die Nummer in Namen wie „Bitcoin 1 (2)“ ändern. Nennst du so einen Namen in einer
  eigenen Tabelle, prüfe ihn.
- **Ledger-Konto mit und ohne `Account xpub`:** Steht ein Konto unter demselben Namen in einem Export mit und in einem ohne diese Angabe,
  zählt es als zwei Wallets. Darauf weist jetzt eine Meldung hin. Vorher geschah das still, wenn sich die Exporte nicht überschnitten.
- **Fehlende Anschaffungsdaten bei Gebühren:** Steuerreport und Steuernachweis weisen jetzt auch dann mit „ACHTUNG“ darauf hin, wenn nur zu
  einer in Bitcoin bezahlten Gebühr der Kauf fehlt, und nennen dieselbe Menge.
- **Weniger fremde Hinweise im Steuernachweis:** Dass ein Dateiformat noch nicht an einem echten Export bestätigt ist, dass eine Datei
  doppelte oder unbestätigte Vorgänge enthielt und woher die Wechselkurse stammen, steht dort nur noch, wenn ein Konto oder eine Wallet aus
  der Datei bzw. der Kurs zu einem ausgewiesenen Vorgang gehört. Fehlen zu einem Abgang Anschaffungsdaten, stehen alle Hinweise zu den
  Dateien weiter im Nachweis, denn jede kann die Ursache sein. Enthält eine Datei nur unbestätigte Vorgänge, bleibt der Hinweis in jedem
  Nachweis. Im Steuerreport stehen die Hinweise zu unbestätigtem Format und zu doppelten oder unbestätigten Vorgängen der KYC-Dateien immer.
- **Keine „noKYC intern“ mehr wegen anderer Kryptowährungen:** Ein Ledger- oder Trezor-Export mit anderen Kryptowährungen erzeugte die Datei auch ohne
  noKYC-Vorgänge. Bei KYC-Dateien steht der Hinweis auf die übersprungenen Zeilen jetzt nur im Log.
- **Nur noch ein Scrollbalken im Handbuch (Desktop):** Neben dem Scrollbalken des Handbuchs war der Balken der Seite dahinter zu
  sehen. Außerdem scrollte das Mausrad am Ende des Handbuchs die Seite dahinter weiter, nach dem Schließen stand sie woanders.
  Der Dialog „Bug melden“ zeigte in niedrigen Fenstern ebenfalls zwei Balken, auch das ist behoben.
- **Eigene Symbole statt Schriftzeichen:** Pfeile, Haken, Warnzeichen und Download-Pfeile sind jetzt eigene Grafiken in
  Textfarbe. Ältere Samsung-Geräte zeigten solche Zeichen als bunte Emoji-Kacheln. In der Auswahl des Dateityps
  steht bei nicht erkannten Dateien kein Kreuz mehr vor dem Text, die rote Markierung bleibt.

## v1.6 — 2026-11-07
- **Kurstabellen bis 06.11.2026:** BTC/EUR-Tagesschlusskurse (Bitstamp) für in BTC bezahlte Gebühren, vorher bis 14.08.2026, und
  EZB-Referenzkurse für USD und CHF, vorher bis 01.10.2026. In BTC bezahlte Gebühren vom 15.08. bis 06.11.2026 werden jetzt bewertet statt
  als „nicht ermittelt“ gemeldet. Käufe und Verkäufe in USD oder CHF vom 02.10. bis 06.11.2026 (z. B. Swissquote, Pocket) werden
  jetzt umgerechnet; vorher brach die Berechnung dort mit einem Hinweis ab. Die Tabellen bis zum Jahresende folgen im Januar.
- **Bug-Report auf kleinen Handys:** Der Dialog lässt sich jetzt scrollen. Auf kleinen Bildschirmen (z. B. Galaxy A5)
  waren Titel, Schließen-Kreuz und der Knopf „Senden“ vorher abgeschnitten und nicht erreichbar.
- **Eigenes Käfer-Symbol** vor „Bug melden“ statt des System-Emojis 🐛, damit es auf jedem Gerät gleich aussieht.
- **Strengere Kontrollen vor dem Veröffentlichen:** Der eigene Android-Code der fertigen App wird Befehl für Befehl mit dem geprüften
  Stand verglichen (Bildschirmschutz, Speichern-Dialog, Link-Sperre); die Link-Liste und die Konfiguration ohne Debug-Zugang werden
  zusätzlich einzeln geprüft. Die Builds brechen ab, wenn unter den Quellen eine nicht versionierte Datei liegt oder ein abgebrochener
  Lauf Reste hinterlassen hat, und die Release-Notiz darf keine Platzhalter oder Codeblöcke enthalten.

## v1.5 — 2026-10-17
- **Desktop: Browser-Engine aktualisiert** (Electron 44.5.1 → 44.7.2 mit Chromium 152.0.7977.149). Die neue Fassung bringt aus
  Chromium und seinen Bausteinen (u. a. V8, ANGLE, Skia, PDFium, WebRTC) übernommene Fehlerkorrekturen mit. Die App hat weiterhin
  keinen Netzzugriff.
- **Android: schmaler System-Scrollbalken in Menüs und Dialogen.** Der Neon-Scrollbalken erscheint nur noch mit Maus oder
  Trackpad (Desktop-App, Browser am Rechner); auf dem Handy zeigt die App den Scrollbalken von Android statt eines festen
  10-px-Balkens.
- **Versionsnummer in der App:** klein im Fuß („v1.5“; die Web-Version zeigt „Web · Stand“ mit Datum, weil sie immer den aktuellen
  Stand ausliefert). Die Version steht auch im Bug-Report und in der Diagnose.
- **Desktop: Links (Spenden, Online-Anleitung, Bug-Report per Mail) bleiben auch nach dem Zurückstellen der Systemuhr klickbar.** Die Sperre gegen
  Fensterfluten (höchstens ein Link je Sekunde) rechnete mit der Systemuhr; wurde sie zurückgestellt (Zeitabgleich, Aufwachen
  mit falscher Uhrzeit), öffnete kein Link mehr, bis die Uhr den alten Stand wieder erreichte. Jetzt läuft die Sperre auf
  einer Uhr, die nie zurückspringt.
- **Bug-Report:** Im Auswahlmenü der Dateitypen brechen lange Namen (Sparrow/Electrum/Trezor/Ledger) bei schmalen Bildschirmen
  um, statt seitlich überzustehen.
- **Kontrolle vor dem Hochladen:** Das Release-Skript lädt APK und Flatpak nur hoch, wenn ihre Quelldateien dem veröffentlichten
  Git-Tag entsprechen, beide seit der Endkontrolle unverändert sind und die APK mit dem Release-Zertifikat sowie die Prüfsumme des
  Flatpaks mit dem GPG-Release-Schlüssel signiert sind.

## v1.4 — 2026-10-03
- **Neu: Wallet-Exporte aus Sparrow, Electrum, Trezor Suite und Ledger Wallet (früher Ledger Live).** Das Programm wird an
  der Kopfzeile erkannt, auch bei älteren Versionen. Jede Wallet ist ein eigener Bestand, bei Ledger jedes Konto. Überträge
  zu Börsen und anderen Wallets verbindet die App über die Transaktions-ID; Netzwerkgebühren und Überweisungen an sich selbst
  werden wie bei der BitBox gebucht, Schenkungen am Wort im Label (nicht bei Ledger, dessen Export kein Label hat). In den
  Finanzamt-Dokumenten heißen sie nur „Sparrow-Wallet“, „Trezor-Wallet 1“ usw. Die Formate stammen aus dem Quellcode der
  Programme und sind noch nicht an echten Exporten bestätigt; der Steuerreport weist je Datei darauf hin. Electrum-Zeiten
  (ohne Zeitzone) gelten als deutsche Ortszeit; Lightning-Zahlungen werden gemeldet, nicht erfasst. In der App: Typ
  „Sparrow/Electrum/Trezor/Ledger (KYC/noKYC)“.
- **Neu: Diagnose für Bug-Reports.** Im Dialog „Bug melden“ erstellt die App auf Wunsch eine Diagnose: erkannte Dateitypen,
  Zeilenzahl, Aufbau der ersten Zeile nicht erkannter Dateien (nur bekannte Spaltennamen) und die Meldungen der letzten
  Berechnung. Dateinamen, Beträge, Tagesdaten, Adressen und Wallet-Namen werden geschwärzt, Jahreszahlen und Zeilennummern
  bleiben stehen; Dateien, die noKYC sein können, werden nur gezählt. Du siehst die Diagnose vor dem Senden vollständig.
  „Log speichern“ sichert das volle Log nur für dich.
- **Fehlermeldungen kommen an:** Seit v1.2 zeigte die App bei jedem Abbruch nur „Dateien oder Einstufung wurden während der Berechnung
  geändert“. Jetzt erscheint die eigentliche Meldung.
- **noKYC-Trennung verschärft:** Kommen noKYC-Coins in einer KYC-Wallet an, bricht die Berechnung jetzt auch ab, wenn die
  Gebühr im Export fehlt, beide Wallets gleich heißen, bei Sammelauszahlungen, Schenkungen an die eigene Wallet,
  gleichnamigen Sammelimport-Konten und abweichendem Betrag ohne Transaktions-ID. Ein Jahr nur mit noKYC-Vorgängen erzeugt
  keinen leeren Steuerreport und Nachweis mehr (betraf auch die Beispieldaten, 2025).
- **Doppelt geladene Wallets** (Jahres- und Gesamtexport, dieselbe Wallet in BitBoxApp und Sparrow) werden erkannt.
- **Robuster:** Lädt der Rechenkern nicht, meldet die App das nach spätestens zwei Minuten (vor allem Web-Version), ein neuer
  Versuch klappt ohne Neuladen. `transfer_zuordnung.csv` aus Excel (Windows-1252) wird gelesen.
- **Bisq:** Der englische Export ist an einem echten Export bestätigt; der Prüfhinweis aus v1.3 entfällt.

## v1.3 — 2026-10-03
- Bisq: auch der **englische Export** wird gelesen (Spaltenköpfe „Trade ID, Date/Time, …“, Werte „Buy BTC“/„Completed“); die
  Zeitstempel der belegten englischen Länder-Einstellungen (GB, US, CA, AU, IN, NZ, DK/FI u. a.) werden erkannt, eine unbekannte
  Form bricht mit Meldung ab, statt falsch gelesen zu werden. Abgeleitet aus dem Bisq-Quellcode und gegen eine
  veröffentlichte Beispieldatei eines echten Exports geprüft, noch nicht gegen einen eigenen — bitte Ergebnis prüfen und Abweichungen melden.
- Bisq: Trades auf Altcoin-Märkten (XMR/BTC, BSQ/BTC …) werden als Veräußerung bzw. Anschaffung von BTC gemeldet statt nur stumm
  gezählt; eine Datei, die nur Verkäufe enthält, bekommt keine zweite Sammelwarnung mehr; eine BOM in der Kopfzeile (Excel) stört nicht mehr.
- **Sammelimport CoinTracking/Blockpit (neu, unbestätigt):** CSV-Exporte aus CoinTracking (Importformat, Handelsliste, Vollansicht)
  und Blockpit (aktuelles und älteres Format) werden gelesen; jedes Konto darin ist eine eigene Wallet, Ein-/Auszahlungen werden
  über die Transaktions-ID mit den BitBox-Exporten verbunden. Die Formate stammen aus der Dokumentation und veröffentlichten
  Beispieldateien, nicht aus einem echten Export: Der Steuerreport zeigt je Datei eine Warnung „Format noch nicht bestätigt“.
  Tausch BTC gegen andere Kryptowährungen, Zuflüsse (Staking, Mining …) und Bezahlungen ohne EUR-Wert im Export werden nicht
  bewertet, sondern laut gemeldet. Konten mit noKYC-Plattformen im Namen (Bisq, RoboSats …) bleiben intern.
- Oberfläche/App: die CSV-Dateien (Käufe, Verkäufe) sind jetzt byte-gleich zur Kommandozeile (Zeilenenden CRLF); bisher LF. Der GUI-Test
  vergleicht die CSV-Dateien seitdem ohne Angleichung der Zeilenenden.
- **Parser-Audit (alle Formate):** Jede Datei wird jetzt vor dem Lesen auf ihre Pflichtspalten geprüft. Bisher machte eine umbenannte
  Spalte oder eine UTF-8-Signatur (BOM, z. B. nach Speichern in Excel als „CSV UTF-8“) aus einer Spalte still „leer“: Pocket-, Bison- und
  Swissquote-Dateien gingen komplett verloren, Strike-Käufe standen mit 0 BTC im Report, Gebühren wurden 0 — ohne jede Meldung.
  Jetzt wird eine BOM überlesen, und eine fehlende oder umbenannte Pflichtspalte bricht den Lauf mit Datei, Zeile und Spalte ab. Ebenso bei Zeilen mit falscher Feldanzahl, einem nicht geschlossenen
  Anführungszeichen (verschluckte bisher den Dateirest), Zeitstempeln ohne Zeitzone, mehrdeutigen Zahlen („2,500“), Nicht-Zahlen,
  negativen Übertragsmengen und leerer Währungsspalte (Swissquote/Pocket buchten einen Fremdwährungsbetrag sonst als EUR).
  Swissquote-Dateien, die als UTF-8 gespeichert wurden, werden gelesen. Eine Datei mit Zeilen, aber ohne eine einzige Transaktion
  wird gemeldet. `manual_sales.csv` und Co. werden unabhängig von Groß-/Kleinschreibung gefunden, fremde CSVs im Hauptordner gemeldet.
  Warnungen sind auf 1.000 je Lauf gedeckelt (vorher war ihre Zahl unbegrenzt), das Log der App auf 5.000 Zeilen,
  ZIP-Inhalte auf 64 MB je Datei / 256 MB gesamt.

## v1.2 — 2026-10-02
- **FiFo jetzt walletbezogen** (BMF-Schreiben vom 06.03.2025, Rn. 61 f.): Jede Wallet ist ein eigener Bestand, jedes Börsenkonto behandelt das
  Tool als eigene Wallet. Bei
  Überträgen zwischen eigenen Wallets gibt die abgebende Wallet ihre ältesten Einheiten ab; Anschaffungsdatum und -kosten wandern mit in die
  empfangende Wallet. Bisher rechnete das Tool einen gemeinsamen Bestand über alle Quellen. Ergebnisse können sich dadurch ändern (andere
  Zuordnung von Verkauf zu Kauf, andere Haltefrist); die Reports erklären die Methode selbst.
- Überträge werden automatisch zugeordnet (Transaktions-ID, sonst Betrag und Zeit innerhalb von 48 Stunden). Sonderfälle wie Sammelauszahlungen
  über die optionale Datei `transfer_zuordnung.csv`. Abgänge ohne erkennbaren Eingang gelten als Übertrag in eine nicht eingelesene eigene
  Wallet und werden gemeldet, nie still als Verkauf gebucht.
- Neue optionale Spalte `wallet` in `manual_buys.csv` und `manual_sales.csv`.
- Steuerreport und Steuernachweis: Abschnitt „Umbuchungen zwischen eigenen Wallets“; der Steuerreport zeigt zusätzlich den Bestand je Wallet
  zum Jahresende. BitBox-Wallets erscheinen dort nur als „BitBox-Wallet“ (bei mehreren „BitBox-Wallet 1“, „BitBox-Wallet 2“ …), nie mit Dateinamen.
- Neue interne Datei `wallet_abgleich_intern_JAHR.txt` (im ZIP unter INTERN-NICHT-WEITERGEBEN): echte Wallet-Namen, alle Zuordnungen, offene
  Punkte und der Vergleich zur bisherigen gemeinsamen Rechnung.
- Strike: die in Bitcoin gezahlte Netzwerkgebühr (`Fee BTC`) wird jetzt als Veräußerung des Gebührenanteils erfasst; bisher ging sie in der
  Auszahlungsmenge unter.
- Oberfläche: Abzeichen „BETA“ entfernt. Hilfetext zum Bisq-Export präzisiert (deutsche Bisq-Oberfläche).
- Internes Audit der neuen Rechenlogik (Rechenlogik und Datenschutz) vor dem Release, alle Funde behoben; neuer Mengenbilanz-Test.

## v1.1 — 2026-10-02
- Spenden-Blitz unten in der App („Energie aufladen · Spenden“) wie in den anderen Alien-Apps. Er öffnet die Spendenseite auf
  alien-investor.org im Browser des Systems; die App selbst bleibt ohne Netz.

## v1.0 — 2026-10-02
- Erste Veröffentlichung als App: **Linux-Desktop (Flatpak)** und **Android (APK)**, frei und quelloffen.
- Derselbe Rechenkern wie CLI und Web-Version (FiFo nach § 23 EStG, Jahresfrist, Freigrenze, Gebühren in Bitcoin
  als Veräußerung des Gebührenanteils, Schenkungen/Spenden als Bestandsabgang), Reports byte-gleich zum CLI.
- Ohne Netz: Rechenkern (Pyodide), EZB-Wechselkurse und BTC-Tagesschlusskurse sind eingebaut. Das Flatpak hat kein
  Netz- und kein Dateisystem-Recht, die Android-App hat keine Internet-Berechtigung (im Manifest steht nur die von AndroidX erzeugte
  app-eigene Signatur-Berechtigung, die nichts freigibt), Screenshots gesperrt.
- CSVs und ZIPs über den Datei-Dialog, Reports über den Speichern-Dialog; Handbuch in der App („?“, Deutsch/Englisch).
- Vor dem Release internes Security-Audit (Funde behoben, siehe Repo-Historie).
