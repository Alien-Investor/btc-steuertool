#!/usr/bin/env bash
# BTC Steuertool Desktop bauen: web/dist → Electron (Version + Hash gepinnt) → app.asar + Fuses
# → Flatpak ohne Netz, als User-Installation. Kein sudo, keine npm-Installationsskripte. Muster: Alien Pass desktop/build-desktop.sh.
set -euo pipefail
cd "$(dirname "$0")"
export GIT_NO_REPLACE_OBJECTS=1   # git-Ersetzungen nie auswerten (v1.7), keine_ersetzungen stoppt sie zusätzlich
# Release-Sperre (v1.5, Vorlage Alien Notes v1.14): alte Prüfdatei zuerst weg — ein abgebrochener Lauf hinterlässt keine gültige
rm -f build/release/bundle.ok
# Gebaut wird aus einem PRIVATEN Abbild von HEAD (git worktree), nie aus dem gemeinsamen Arbeitsbaum (Release-Audit v1.5 R2-1 #1, R2-2-2):
# flatpak-builder las Starter, .desktop, icon.svg und Manifest, node pack.mjs lief — Minuten nach der Summenbildung. Eine zweite Sitzung, die
# eine Datei ändert und zurückstellt (auch „git stash … git stash pop“), bekam eine gültige bundle.ok mit fremdem Inhalt. Ohne Git (Selbstbau
# aus einem Archiv) wird wie bisher im Ordner gebaut — das ist dann kein Release-Build und bekommt keine bundle.ok (v1.6).
REPO="$(cd .. && pwd)"
# Gibt es ein Git-Verzeichnis, aber git scheitert (kein git im PATH, verbogenes GIT_DIR …), wird NICHT still im gemeinsamen Ordner gebaut
# (v1.6, Querfund Alien Pass v1.23 c-5) — Selbstbau ohne Git nur, wenn es wirklich kein Repo ist
if [ "${STEUERTOOL_IM_ABBILD:-}" != 1 ] && [ -e "$REPO/.git" ] && ! git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "FEHLER: $REPO/.git vorhanden, aber git rev-parse scheitert (git im PATH? GIT_DIR?) — kein Bau im gemeinsamen Ordner." >&2; exit 1
fi
if [ "${STEUERTOOL_IM_ABBILD:-}" != 1 ] && git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  [ -z "$(git -C "$REPO" status --porcelain --untracked-files=no)" ] || { echo "FEHLER: nicht committete Änderungen — gebaut wird HEAD, erst committen." >&2; exit 1; }
  source "$REPO/release-quellen.sh"
  keine_ersetzungen "$REPO" || exit 1
  abbild_vorpruefung desktop "$REPO" || exit 1   # nicht versionierte Eingaben, Reste abgebrochener Läufe (v1.6, Pass c-7/c-9)
  [ -d "$REPO/web/vendor" ] || { echo "FEHLER: web/vendor fehlt — web/vendor-setup.sh" >&2; exit 1; }
  mkdir -p "$ABBILD_ORT"; ABB="$(mktemp -d "$ABBILD_ORT/desktop.XXXXXX")"; abbild_lauf "$ABB"
  aufraeumen() { git -C "$REPO" worktree remove --force "$ABB/repo" >/dev/null 2>&1 || true; rm -rf "$ABB"; git -C "$REPO" worktree prune || true; }
  trap aufraeumen EXIT
  git -C "$REPO" worktree add -q --detach "$ABB/repo" HEAD
  cp -a "$REPO/web/vendor" "$ABB/repo/web/vendor"   # nicht versioniert; web/build.sh prüft es gegen web/vendor.sha256 aus HEAD
  echo "Abbild von HEAD $(git -C "$ABB/repo" rev-parse --short HEAD): $ABB/repo"
  rc=0; STEUERTOOL_IM_ABBILD=1 bash "$ABB/repo/desktop/build-desktop.sh" || rc=$?
  [ "$rc" = 0 ] || { echo "FEHLER: Build im Abbild gescheitert (rc=$rc)" >&2; exit "$rc"; }
  rm -rf build/release
  [ ! -e build/release ] || { echo "FEHLER: desktop/build/release ließ sich nicht leeren" >&2; exit 1; }
  mkdir -p build/release
  B="$(cd "$ABB/repo/desktop/build/release" && ls -1 *.flatpak)"; [ "$(grep -c . <<<"$B")" = 1 ] || { echo "FEHLER: nicht genau ein Bundle im Abbild" >&2; exit 1; }
  cp "$ABB/repo/desktop/build/release/$B" "$ABB/repo/desktop/build/release/SHA256SUMS" build/release/
  cp "$ABB/repo/desktop/build/release/bundle.ok" build/release/bundle.ok   # Prüfdatei zuletzt, nur zu genau diesem Bundle
  [ "$(sha256sum < "build/release/$B" | cut -d' ' -f1)" = "$(head -1 build/release/bundle.ok)" ] || { rm -f build/release/bundle.ok; echo "FEHLER: Kopie aus dem Abbild ≠ bundle.ok" >&2; exit 1; }
  echo "Bundle: desktop/build/release/$B (aus dem Abbild von HEAD)"; cat build/release/SHA256SUMS
  echo "Signieren (Nutzer): gpg --local-user 100F9E25BFAEA807DBC357D750C0D78583BFCB81 --armor --detach-sign $REPO/desktop/build/release/SHA256SUMS"
  exit 0
fi
if [ "${STEUERTOOL_IM_ABBILD:-}" = 1 ]; then   # nur im Abbild, nie im gemeinsamen Arbeitsbaum (von Hand gesetzt gäbe sie sonst eine gültige bundle.ok)
  case "$(pwd -P)/" in "$(realpath -m "$HOME/.cache/btc-steuertool-abbild")"/*) ;;
    *) echo "FEHLER: STEUERTOOL_IM_ABBILD=1 nur im Abbild unter ~/.cache/btc-steuertool-abbild/" >&2; exit 1;; esac
fi
# ── ab hier im Abbild (oder Selbstbau ohne Git) ──
# In main() (v1.7, Querfund Sachwert-Tresor run-12 #5): bash läse das Skript sonst Befehl für Befehl von der Platte, ein Build-Schritt könnte den Rest samt
# Endkontrolle umschreiben. Bewusst nicht eingerückt.
main() {

EL_VER="44.7.2"
EL_SHA="777b26a64aee3d185acb9f93c04782bb51eae7c2c61c793963ef24374e5a1539"   # electron-v44.7.2-linux-x64.zip (SHASUMS256.txt des Release, gegengeprüft mit checksums.json aus npm electron@44.7.2; v1.5, gleiche Engine wie Alien Pass v1.22, Sachwert-Tresor v3.11, Alien Notes v1.14, hier am 17.10.2026 geprüft)
APP_ID="org.alieninvestor.steuertool"
CACHE="$HOME/.cache/btc-steuertool-desktop"
ZIP="$CACHE/electron-v$EL_VER-linux-x64.zip"

mkdir -p "$CACHE"
if [ ! -f "$ZIP" ]; then
  curl -q -fL --proto '=https' --proto-redir '=https' --tlsv1.2 -o "$ZIP.part" "https://github.com/electron/electron/releases/download/v$EL_VER/electron-v$EL_VER-linux-x64.zip"
  mv "$ZIP.part" "$ZIP"
fi
echo "$EL_SHA  $ZIP" | sha256sum -c --quiet - || { echo "FEHLER: Hash des Electron-Archivs weicht ab — Build abgebrochen!"; exit 1; }
echo "Electron $EL_VER: Hash OK."

[ -f ../web/vendor/pyodide/pyodide.asm.wasm ] || { echo "FEHLER: erst web/vendor-setup.sh (Pyodide fehlt)" >&2; exit 1; }

# Prüfsummen der Quellen, aus denen das Bundle entsteht, VOR dem Bau (Liste: release-quellen.sh): make-release.sh vergleicht sie mit dem Tag —
# ein veraltetes oder aus einem anderen Stand gebautes Bundle geht so nicht neben der richtigen APK raus. Ändert sich etwas während des Baus: Abbruch.
source ../release-quellen.sh
ZIP_LESER="$(realpath ../zip-leser.mjs)"   # Beispiel-ZIP in engine_inhalt (v1.7); Info-ZIP unten nur für das hash-gepinnte Electron-Archiv
DESK_SUMS0="$(cd .. && quellen_summen desktop)" || { echo "FEHLER: Quellenliste unvollständig (release-quellen.sh)" >&2; exit 1; }
# Build-Werkzeuge (asar, fuses) frisch aus dem Lock — NACH der Summenbildung, dann gegen genau diese Lock geprüft (R1 a-A5, R2-1 #2)
# Nichts im Hüllen-Ordner, das npm ci am Lock vorbei lenkt (v1.6, Querfund Alien Pass v1.23 c-6: script-shell, Registry, Entpack-Pfad)
for c in .npmrc .prebuild-installrc npm-shrinkwrap.json; do
  [ ! -e "$c" ] && [ ! -L "$c" ] || { echo "FEHLER: desktop/$c — lenkt npm am Lock vorbei (nicht in release-quellen.sh). Entfernen." >&2; exit 1; }
done
npm ci --ignore-scripts --no-audit --no-fund
lock_gleich . || { echo "FEHLER: node_modules ≠ package-lock.json nach npm ci" >&2; exit 1; }
# Jede Datei, die das Flatpak-Manifest einbindet (path:), muss in der Quellenliste stehen — icon.svg fehlte (Release-Audit R1 a-A2/b-B2)
while read -r mp; do
  [ "$mp" = ../build/electron ] && continue
  rel="$(realpath -m --relative-to=.. "flatpak/$mp")"
  (cd .. && feste_quellen desktop) | grep -qxF "$rel" || { echo "FEHLER: $rel (Manifest) fehlt in release-quellen.sh" >&2; exit 1; }
done < <(sed -n -E 's/^ *(- +)?path: *//p' flatpak/$APP_ID.yml)
# Andere Formen, Quellen einzubinden (paths:, url:, Modul-Dateien), unterstützt die Prüfung nicht — dann lieber abbrechen (R2-1 #6)
! grep -qE '^ *(- +)?(paths|url|mirror-urls) *:|^ *(- +)?type: *(archive|git|patch|script|shell|extra-data|svn|bzr|inline)( |$)|^ *- +[^ :]+\.(ya?ml|json) *$' flatpak/$APP_ID.yml \
  || { echo "FEHLER: Manifest bindet Quellen in einer nicht geprüften Form ein (paths/url/Modul-Datei)" >&2; exit 1; }
# Eigener Befehl, nicht links von && — sonst greift set -e nicht und ein Fehler würde still übergangen (Alien Pass Audit run-6 #6)
../web/build.sh || { echo "FEHLER: web/build.sh fehlgeschlagen — Build abgebrochen!" >&2; exit 1; }
VNAME=$(grep '^VERSION_NAME=' ../VERSION | cut -d= -f2 | tr -d '[:space:]')
DREV=$(grep '^DESKTOP_REV=' ../VERSION | cut -d= -f2 | tr -d '[:space:]')
[[ "$VNAME" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || { echo "FEHLER: VERSION_NAME fehlt oder ungültig in VERSION" >&2; exit 1; }
[[ "$DREV" =~ ^[1-9][0-9]*$ ]] || { echo "FEHLER: DESKTOP_REV fehlt oder ungültig in VERSION" >&2; exit 1; }
# Reiner Engine-Neubau (nur DESKTOP_REV hoch) bekommt ein -rN im Dateinamen; die App-Version bleibt VERSION_NAME
TAG="$VNAME"; [ "$DREV" = 1 ] || TAG="$VNAME-r$DREV"

rm -rf build   # eigener Befehl: links von && griffe set -e nicht (R2-1 #5)
[ ! -e build ] || { echo "FEHLER: desktop/build ließ sich nicht entfernen" >&2; exit 1; }
mkdir -p build/app build/electron
# Entpackt wird eine eigene Kopie, unmittelbar davor geprüft (v1.7, Tresor run-12 #6): zwischen der Prüfung oben und hier liegen npm ci und web/build.sh,
# und der Cache-Ordner ist für jeden Prozess des Nutzers offen
cp "$ZIP" build/electron.zip
echo "$EL_SHA  build/electron.zip" | sha256sum -c --quiet - || { echo "FEHLER: Electron-Archiv hat sich seit der Prüfung geändert — Build abgebrochen!" >&2; exit 1; }
/usr/bin/unzip -q build/electron.zip -d build/electron
rm -f build/electron.zip
rm -f build/electron/chrome-sandbox build/electron/resources/default_app.asar   # Sandbox kommt im Flatpak über zypak
cp main.js preload.js atomic.js icon.png build/app/
cp -r ../web/dist build/app/www
# Inhalt = Quellen VOR dem Bau (Release-Audit R1 a-A3): ändert eine zweite Sitzung Quellen, baut neu und stellt zurück, passt der Arbeitsbaum
# am Ende wieder — die Kopien im Bundle nicht. Darum jede Kopie gegen DESK_SUMS0: Hülle, www (Engine, vendor, index.html), Dateimenge.
printf '%s\n' "$DESK_SUMS0" > build/quellen.sum
for f in main.js preload.js atomic.js icon.png; do
  [ "$(_hash "build/app/$f")" = "$(cd .. && _summe @desktop/build/quellen.sum "desktop/$f")" ] || { echo "FEHLER: $f im Bundle ≠ Quelle vor dem Bau — neu bauen!" >&2; exit 1; }
done
(cd .. && engine_inhalt desktop/build/app/www @desktop/build/quellen.sum && vendor_inhalt desktop/build/app/www/vendor @desktop/build/quellen.sum \
  && index_inhalt desktop/build/app/www/index.html @desktop/build/quellen.sum web) || { echo "FEHLER: www/ im Bundle ≠ Quellen vor dem Bau — neu bauen!" >&2; exit 1; }
[ "$(cd build/app/www && find . -type f -o -type l | sed 's#^\./##' | LC_ALL=C sort)" = "$(cd .. && web_soll @desktop/build/quellen.sum)" ] \
  || { echo "FEHLER: www/ im Bundle hat andere Dateien als vorgesehen — neu bauen!" >&2; exit 1; }
printf '{"name":"btc-steuertool","productName":"BTC Steuertool","version":"%s","main":"main.js","private":true}\n' "$VNAME" > build/app/package.json
node pack.mjs build/app build/electron

# Genauer Soll-Vergleich statt Sperrliste: jedes zusätzliche Recht bräche das Versprechen „kein Netz, keine Dateien“
WANT=$(printf '[Context]\nshared=ipc;\nsockets=wayland;fallback-x11;\ndevices=dri;')

# Der Builder läuft selbst als Flatpak und sieht nur ~/ — deshalb liegt alles unter desktop/build/
# Erst bauen, dann die Rechte am gebauten Stand prüfen, erst danach installieren
flatpak run org.flatpak.Builder --force-clean --state-dir=build/.flatpak-builder build/fp flatpak/$APP_ID.yml
# Ausgabe des Builders gegen die Quellen vor dem Bau (R2-2-2): Starter, .desktop, Icon byte-gleich, main/ = geprüftes build/electron
for paar in "bin/btc-steuertool:desktop/flatpak/btc-steuertool.sh" "share/applications/$APP_ID.desktop:desktop/flatpak/$APP_ID.desktop" \
            "share/icons/hicolor/scalable/apps/$APP_ID.svg:desktop/icon.svg"; do
  [ "$(_hash "build/fp/files/${paar%%:*}")" = "$(cd .. && _summe @desktop/build/quellen.sum "${paar#*:}")" ] \
    || { echo "FEHLER: ${paar%%:*} im gebauten Stand ≠ ${paar#*:} vor dem Bau — nicht installiert!" >&2; exit 1; }
done
diff -r build/fp/files/main build/electron >/dev/null || { echo "FEHLER: /app/main ≠ build/electron — nicht installiert!" >&2; exit 1; }
PRE=$(awk '/^\[/{skip=($0=="[Application]"||$0=="[Build]"||$0 ~ /^\[Extension .*\.Debug\]$/)} !skip' build/fp/metadata | sed '/^$/d')
WANT_META=$(printf '[Context]\nshared=ipc;\nsockets=fallback-x11;wayland;\ndevices=dri;')
if [ "$PRE" != "$WANT_META" ]; then echo "$PRE"; echo "FEHLER: Rechte im gebauten Stand weichen vom Soll ab — nicht installiert!" >&2; exit 1; fi
flatpak run org.flatpak.Builder --user --install --export-only --repo=build/repo --state-dir=build/.flatpak-builder build/fp flatpak/$APP_ID.yml

# Endkontrolle an der installierten App: kein Netz, kein Dateisystem, nur Anzeige + GPU
PERM=$(flatpak info --user --show-permissions "$APP_ID")
echo "$PERM"
if [ "$(echo "$PERM" | sed '/^$/d')" != "$WANT" ]; then echo "FEHLER: Flatpak-Rechte weichen vom Soll ab — abgebrochen!" >&2; exit 1; fi
echo "Endkontrolle OK: kein Netz, kein Dateisystem. Start: flatpak run $APP_ID"

# Release-Datei: Flatpak-Bundle aus demselben Repo wie die geprüfte Installation; die Laufzeit lädt flatpak beim Nutzer von Flathub nach.
mkdir -p build/release
BUNDLE="btc-steuertool-$TAG-linux-x86_64.flatpak"
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo build/repo "build/release/$BUNDLE" "$APP_ID"
(cd build/release && sha256sum "$BUNDLE" > SHA256SUMS)
[ "$(cd .. && quellen_summen desktop)" = "$DESK_SUMS0" ] || { echo "FEHLER: Quellen haben sich während des Baus geändert — neu bauen!" >&2; exit 1; }
lock_gleich . || { echo "FEHLER: node_modules hat sich während des Baus geändert" >&2; exit 1; }
# Prüfdatei (wird NICHT hochgeladen): 1. Zeile Bundle-Hash, 2. Zeile Electron-Pin, danach die Quellen (make-release.sh gleicht sie mit dem Tag ab).
# Nur aus dem Abbild (v1.6, Pass c-5): ein Selbstbau ohne Git (Archiv) bekommt keine — make-release.sh lädt ohne sie nichts hoch.
if [ "${STEUERTOOL_IM_ABBILD:-}" = 1 ]; then
  { sha256sum "build/release/$BUNDLE" | cut -d' ' -f1; echo "electron $EL_VER $EL_SHA"; echo "$DESK_SUMS0"; } > build/release/bundle.ok
else
  echo "Hinweis: Selbstbau ohne Git — keine bundle.ok (kein Release-Build)."
fi
echo "Bundle: desktop/build/release/$BUNDLE"; cat build/release/SHA256SUMS
echo "Signieren (Nutzer): gpg --local-user 100F9E25BFAEA807DBC357D750C0D78583BFCB81 --armor --detach-sign desktop/build/release/SHA256SUMS"
}
main "$@"; exit $?
