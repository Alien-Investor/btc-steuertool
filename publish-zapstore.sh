#!/usr/bin/env bash
# Veröffentlicht das BTC Steuertool im Nostr Zap Store.
# DU führst das selbst aus (per `! bash publish-zapstore.sh`), damit der Signer (SIGN_WITH) und der Upload zu
# cdn.zapstore.dev + Relays NICHT durch Claudes Bash-Wächter laufen. Während des Laufs: Amber-Push am Handy bestätigen.
# Signer: eigene .env im Repo (gitignored), sonst der bewährte Bunker aus Alien Pass — ein frisch erzeugter Bunker
# hängt beim ersten Kontakt gern (Lehre Alien Notes 24.09.2026, Skill app-release).
set -euo pipefail
cd "$(dirname "$0")"

ENVF=".env"; [ -f "$ENVF" ] || ENVF="$HOME/projekte/alien-pass/.env"
[ -f "$ENVF" ] || { echo "FEHLER: keine .env mit SIGN_WITH=bunker://… gefunden"; exit 1; }
set -a; source "$ENVF"; set +a
case "${SIGN_WITH:-}" in
  bunker://*) ;;
  *) echo "FEHLER: SIGN_WITH in $ENVF ist kein bunker://-String"; exit 1;;
esac

# zsp 2.x erkennt Versionsköpfe nur als „## [1.7]“ und liest nur Dateien im yaml-Ordner. Unsere Köpfe heißen „## v1.7“ (make-release.sh verlangt das),
# sonst ginge der GANZE Changelog als Release-Notiz raus. Darum: umgeschriebene Kopie plus yaml, die darauf zeigt; beide werden am Ende gelöscht.
NOTES="$(awk '/^release_notes:/{print $2}' zapstore.yaml)"
trap 'rm -f .zapstore-lauf.md .zapstore-lauf.yaml' EXIT
sed -E 's/^## v([0-9]+(\.[0-9]+)+)( .*)?$/## [\1]\3/' "$NOTES" > .zapstore-lauf.md
VER="$(sed -n 's/^VERSION_NAME=//p' VERSION | tr -d "\"' ")"
# Genau ein Kopf der aktuellen Version, mit Datum: sonst ginge „in Arbeit“ in die Release-Notiz (Audit v1.7, c-6 und r2c-9)
awk -v v="$VER" 'BEGIN{p="## [" v "] — "} $1=="##" && $2=="[" v "]" {n++} index($0,p)==1 && substr($0,length(p)+1) ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ {ok++} END{exit !(n==1 && ok==1)}' .zapstore-lauf.md \
  || { echo "FEHLER: in $NOTES muss genau ein Kopf „## v$VER — JJJJ-MM-TT“ stehen"; exit 1; }
sed 's#^release_notes:.*#release_notes: ./.zapstore-lauf.md#' zapstore.yaml > .zapstore-lauf.yaml

echo "→ Starte zsp publish (Signer aus $ENVF, Amber-Push gleich bestätigen)…"
~/.local/bin/zsp publish .zapstore-lauf.yaml --quiet --skip-preview --no-compress "$@"
