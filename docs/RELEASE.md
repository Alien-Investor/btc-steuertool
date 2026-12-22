# BTC Steuertool — Release-Sperre und Endkontrolle

Vor jedem Build und vor jeder Änderung an Build-, Prüf- oder Release-Skripten lesen. „Stand“ meint den Abschnitt Release in `CLAUDE.md`.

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
**Alles außerhalb von `assets/` (v1.7):** `mobile/apk-eintraege.pin` hält Hash und Name jedes Eintrags (dex, Ressourcen, `META-INF`, `assets/dexopt/`) und das
ganze Manifest (Version gegen `VERSION` geprüft und maskiert), der Signing Block darf nur die v2-Signatur tragen (`sigblock_ok`; die für Google verschlüsselte
Bibliotheksliste schaltet `patch-hardening.mjs` ab). Nach einem Update von Capacitor, AGP/Build-Tools, Abhängigkeiten oder dem Icon bricht der Build ab:
`diff mobile/apk-eintraege.pin mobile/build/apk-eintraege.ist` ansehen, bewusst übernehmen, im Commit begründen.
**Umgebung des Nutzers wirkt nicht hinein (v1.7):** `rsync`, `curl` und `jq` laufen ohne `~/.popt`, `~/.curlrc`, `~/.jq`; aus `env.sh` kommen nur zwei Pfade als
Daten (`umgebung_lesen`), `apksigner` hat eine leere Umgebung; git-Ersetzungen (`refs/replace`) stoppen. Neue Aufrufe nur über diese Funktionen
(`tests/test_release_schutz.py`). Der innere Lauf aller drei Skripte steht in `main()`, das Electron-Archiv wird unmittelbar vor dem Entpacken an einer Kopie geprüft.
**Vor und nach jedem Upload (v1.7):** `kopien_ok` vergleicht die Kopien mit den geprüften Hashes, `nachkontrolle` lädt die öffentlichen Dateien anonym und
vergleicht sie; die Download-Seite geht erst danach hoch. Bei „NICHT die geprüfte Fassung“ zurückziehen und die Ursache suchen, nicht neu hochladen.
Signatur: `gpgv` mit dem Schlüssel aus dem Tag in eigenem Wegwerf-Home (GOODSIG + VALIDSIG-Hauptschlüssel, kein Widerruf, abgelaufen mit eigener Meldung).
Der Release-Schlüssel läuft am 21.09.2028 ab: nach einer Verlängerung `alien-investor-release-key.asc` in allen vier Repos neu exportieren und mit dem
nächsten Tag ausliefern. Release-Notiz: keine eckigen Klammern (auch Kästchen/Links), kein `<Wort>`, kein HTML-Kommentar, kein `@` außerhalb von Backticks, keine zwei Backticks hintereinander, kein Codeblock, Abschnitt endet an `## vX.Y`.
`make-release.sh` lädt die Prüffunktionen aus dem Tag. **Kein `-rN`-Release:** ein Electron-Wechsel geht nur mit einem regulären Release raus, für
einen reinen Desktop-Neubau gibt es keinen geprüften Weg (Querfund Alien Pass v1.23 c-2).
Restgrenzen (bewusst): Flatpak-BaseApp und Gradle-Distribution/-Abhängigkeiten nicht gepinnt
(`~/.gradle`), `fonts.css` nur über `vendor.sha256`, `env.sh`/`ANDROID_HOME` ist Vertrauensanker. Trockenproben (Wegwerf-Klon, Netz gestubbt): siehe „Stand“ oben (`run-4/sperre`; bei neuer Version Pfad und Versionsnummer in einer Kopie umstellen).
