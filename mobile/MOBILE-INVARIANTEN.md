# MOBILE-INVARIANTEN.md — BTC Steuertool Android (Capacitor)

Vor jeder Änderung an `mobile/` oder an der Weiche `DROID` in `web/index.html` hier lesen. Vorlage ist Alien Pass
(`~/projekte/alien-pass/`: `build-apk.sh`, `patch-hardening.mjs`, `patch-signing.mjs`), Schwester-Hülle ist `desktop/`
(`desktop/DESKTOP-INVARIANTEN.md`). Was dort begründet ist, gilt hier sinngemäß.

## Grundsatz
- **Ein Code, kein Fork.** Die APK enthält `web/dist` unverändert (Ergebnis von `web/build.sh`), `mobile/build-www.sh` setzt nur das
  CSP-Meta-Tag ein. Alles Android-Spezifische in der GUI hängt an `DROID` (gleiche Schnittstelle wie `DESK`: `saveFile(name, bytes)`),
  gemeinsames App-Verhalten an `SHELL = DESK || DROID`, der App-Kopf an `html.app` (frühes Skript im `<head>`).
- **Engine nie in JS nachbauen.** Pyodide läuft im Web-Worker wie im Web — am Gerät gemessen 02.10.2026: Rechenkern 1–2 s, Berechnen sofort.
- **`mobile/android/` ist generiert** (gitignored, `npx cap add android` + `cap sync`). Jede Änderung an Android-Dateien gehört in
  `patch-hardening.mjs` / `patch-signing.mjs` / `icons.py`, nie direkt nach `android/`.
- **Capacitor gepinnt** (`6.2.2`, exakt in `package.json`, `CAP_PIN` in `build-apk.sh`, Stand wie Alien Pass). Anheben nur nach Review von
  `Bridge.launchIntent` (LinkGuard hängt daran), `BridgeWebViewClient.shouldInterceptRequest` (CSP-Header) und `WebViewLocalServer`
  (`.wasm` muss `application/wasm` bleiben).

## Härtung (`patch-hardening.mjs`, Endkontrolle in `build-apk.sh` an der FERTIGEN APK)
- **Nichts Fremdes außerhalb von `assets/`** (seit v1.7): Einträge und Manifest der fertigen APK = `mobile/apk-eintraege.pin`, im Signing Block nur die
  v2-Signatur. `dependenciesInfo` bleibt abgeschaltet: Sonst legt das Android-Gradle-Plugin eine Bibliotheksliste in die APK, die nur Google entschlüsseln kann.
- **Die fertige APK liest nur `zip-leser.mjs`** (Repo-Root, seit v1.7, Aufruf `zip_lesen` in `release-quellen.sh`), nie `unzip` und nie Python
  `zipfile`: Beide nehmen den Namen aus dem Unicode-Zusatzfeld 0x7075, Android den Rohnamen, eine präparierte APK zeigte der Prüfung sonst
  andere Inhalte als dem Gerät. Der Leser lehnt jeden mehrdeutigen ZIP-Aufbau ab (Regeln im Dateikopf, Tests `tests/test_zip_leser.py`),
  `kein_infozip` stoppt einen Rückfall. `readZip` ist wortgleich mit Sachwert-Tresor v3.13. Lehnt er nach einem AGP-Update eine echte APK ab:
  Aufbau ansehen, nie die Regel lockern oder auf `unzip` ausweichen. Von Hand mit `apksigner` signierte Proben haben eine Lücke vor dem
  Signing Block und fallen deshalb durch, Gradle-Builds nicht (v1.0 bis v1.6 gemessen).
- **Keine Berechtigung**, auch nicht INTERNET. Erlaubt ist nur die AndroidX-Signatur-Permission der App selbst. Pyodide, Stdlib, `src/*.py`
  und die Kurstabellen kommen aus der APK über Capacitors lokalen Server (`https://localhost`).
- `allowBackup=false` + `dataExtractionRules` (root-Ausschluss Cloud und Gerät-zu-Gerät), nicht debuggable.
- **FLAG_SECURE** (Steuerzahlen, Bestände). Keine `confirm()`/`alert()` in der GUI verwenden — Systemdialoge erben FLAG_SECURE nicht.
- WebView enger als Capacitor-Standard: keine Geolocation, keine Fenster per JS, `allowFileAccess=false`.
- **CSP doppelt:** Meta-Tag (Seite, ab dem ersten Byte) + Antwort-Header über den eigenen `BridgeWebViewClient` (gilt auch für den Worker,
  das Meta-Tag nicht). Inhalt = `CSP` aus `desktop/main.js`, `connect-src 'self'` (Pyodide fetcht vom eigenen Ursprung), `'unsafe-inline'`
  wie Desktop/Web (GUI-Inline-Skript; Capacitor injiziert seine Brücke ebenfalls inline).
- **LinkGuard** (Plugin, `shouldOverrideLoad`): keine Navigation weg von `https://localhost`. Nach außen nur die Liste `LINKS` und ein `mailto`
  an `MAIL` mit höchstens `subject`/`body` und ≤ `MAIL_MAX` Zeichen — beides **aus `desktop/main.js` gelesen** (eine Liste für Flatpak und APK).
  Neuer Link in der GUI = Eintrag in `desktop/main.js` `LINKS` + Desktop-Test; die APK übernimmt ihn beim nächsten Build.
- **SaveFile** (Plugin, einzige Brücke): `save({name, data(base64)})` → Android-Speichern-Dialog (SAF `ACTION_CREATE_DOCUMENT`), Name
  `^[\w.-]{1,120}\.(txt|csv|zip)$`, ≤ 50 MB, Schreiben mit `"wt"` (überschreibt sauber). Abbruch → `{saved:false}` → GUI meldet nichts.
  **Die Bytes liegen während des Dialogs nur im Plugin-Feld `pending`, nie in der PluginCall** (`call.getData().remove("data")`),
  `saveInstanceState()` liefert `null`, jede Call wird in `onPicked` freigegeben. Sonst schreibt Capacitor die Optionen der letzten
  Activity-Call beim Verdecken der App zweimal als UTF-16 ins Instance-State-Bundle → `TransactionTooLargeException` ab ~190 KB,
  0-Byte-Datei, App stürzt danach bei jedem Wechsel in den Hintergrund ab (Audit run-1, R-1; Beispieldaten sind dafür zu klein —
  Gerätetest mit großem Datensatz > 200 KB). Nur ein Dialog gleichzeitig; eine leere Datei nach Fehler/Neustart wird gelöscht (nur bei 0 Byte).
  `patch-hardening.mjs` bricht ab, wenn der erzeugte Code das nicht mehr enthält.
- **Capacitor-Kernplugins:** `DisableDeploy` in `res/xml/config.xml` (sonst setzt Seiten-JS über `WebView.setServerBasePath` +
  `persistServerBasePath` dauerhaft einen anderen Ursprung), `/_capacitor_file_/` und `/_capacitor_content_/` antworten 404,
  `setAllowContentAccess(false)`.
- Import bleibt `<input type=file multiple>` ohne `accept` (Capacitor-Dateiauswahl, Mehrfachauswahl + ZIP am Gerät bestätigt 02.10.2026).

## Weiche in `web/index.html`
- `html.app`: App-Kopf wie Alien Pass / Tresor / Notes (Sprache links, „?“ rechts, Logo mittig), Website-Leiste (Zentrale, BETA) aus,
  Darstellung Neon/Soft als Leiste im Fuß. Gilt für Flatpak und APK.
- `SHELL`: Titel ohne „im Browser“, Knöpfe „…speichern“, Downloads (auch Beispieldaten-ZIP) über `saveFile`.
- `DROID`: Privacy-Text `privacyDroid`, Dropzone „antippen“ statt „ziehen“ (`dzLeadTouch`/`dzTryTouch`), Bug-Report-Version „Android“.

## Bauen, Testen, Release
- Keystore einmalig: `mobile/make-keystore.sh` → `~/.android-keys/steuertool-release.jks` + `steuertool-keystore.properties` (chmod 600,
  Passwort nie ausgeben). Zertifikat SHA-256 `26c5e094a8b7650ca665014d0c3a8ba682b17c05f53c6cdef055d07ce984bf0b`.
- Bauen: `mobile/build-apk.sh` → `mobile/build/release/btc-steuertool-<VERSION_NAME>.apk` + `.sha256`.
- Version: `VERSION` im Repo-Root, `VERSION_CODE` **je Release hochzählen** (sonst kein Update bei Android/Obtainium).
- Gerätetest (kein adb): APK in `~/Sync/sachwert-tresor/`, Beispieldaten → „Alle Dateien speichern (ZIP)“ in den Sync-Ordner,
  dann am Rechner gegen die CLI-Referenz vergleichen (`--all --nachweis --csv`). 02.10.2026: 18/18 Dateien byte-gleich.
- Release über Skill `app-release` (Android-Zweig) gemeinsam mit dem Flatpak.
