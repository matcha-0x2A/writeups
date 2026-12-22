#!/usr/bin/env bash
# Walkthrough / smoke-test de la frise complete.
#   ./clients/solve.sh [host]
# Deroule les protocoles, lit le coupon (acrostiche de la carte), commande une
# pizza (qui renvoie vers IRC), et reclame le flag au bot avec le coupon.
set -euo pipefail

HOST="${1:-localhost}"
NNTP="${NNTP_PORT:-119}"
FINGER="${FINGER_PORT:-79}"
WAIS="${WAIS_PORT:-210}"
GOPHER="${GOPHER_PORT:-70}"
GEMINI="${GEMINI_PORT:-1965}"
SMTP="${SMTP_PORT:-25}"
POP3="${POP3_PORT:-110}"
IRC="${IRC_PORT:-6667}"
HERE="$(cd "$(dirname "$0")" && pwd)"

line() { printf '\n===== %s =====\n' "$1"; }

line "1. NNTP :$NNTP"
printf 'GROUP net.capsule.announce\r\nARTICLE 1\r\nQUIT\r\n' | nc -q2 "$HOST" "$NNTP" \
  | grep -i finger || true

line "2. finger :$FINGER"
printf 'archivist\r\n' | nc -q2 "$HOST" "$FINGER" | grep -iE 'base|recherche' || true

line "3. WAIS :$WAIS"
python3 "$HERE/wais-client.py" "$HOST" "$WAIS" capsule solaris | grep -i gopher || true

line "4. gopher :$GOPHER"
printf '\r\n' | nc -q2 "$HOST" "$GOPHER" | grep -i gemini || true

line "5. gemini :$GEMINI  — la carte de la pizzeria"
printf 'gemini://%s:%s/\r\n' "$HOST" "$GEMINI" \
  | openssl s_client -quiet -connect "$HOST:$GEMINI" 2>/dev/null \
  | grep -iE 'OFFRE|2e livraison|remis' | head -2 || true

line "6a. mail :$SMTP/$POP3  — 1 pizza NE debloque PAS l'offre (pas de coupon)"
ONE="$(SMTP_PORT="$SMTP" POP3_PORT="$POP3" "$HERE/order-pizza.sh" "$HOST" 1)"
printf '%s' "$ONE" | grep -qiE 'coupon *:|P1ZZ4-' && echo "!! coupon livre des 1 pizza (bug)" \
  || echo "OK — 1 pizza : pas de coupon (c'est toutes les 2)."

line "6b. mail :$SMTP/$POP3  — 2 pizzas -> le coupon est REMIS"
DELIV="$(SMTP_PORT="$SMTP" POP3_PORT="$POP3" "$HERE/order-pizza.sh" "$HOST" 2)"
COUPON="$(printf '%s' "$DELIV" | grep -oiE 'submit_coupon +[^ ]+' | awk '{print $2}' | head -1 | tr -d '\r')"
printf 'coupon remis avec la 2e pizza : %s\n' "${COUPON:-INTROUVABLE}"

line "7. IRC :$IRC  — mauvais coupon (doit REFUSER, un anchois est attendu ici)"
BAD="$(IRC_PORT="$IRC" "$HERE/irc-claim.sh" "$HOST" "NOPE" || true)"
if printf '%s' "$BAD" | grep -qi 'Coupon valide'; then
  echo "!! le bot a valide un mauvais coupon (bug)"; exit 1
fi
printf '%s' "$BAD" | grep -qi 'brb{' \
  && echo "OK — coupon invalide refuse ; anchois de consolation croise (normal)." \
  || echo "OK — coupon invalide refuse (pas d'anchois cette fois, ok aussi)."

line "7bis. IRC :$IRC  — coupon de la 2e pizza (doit rendre le VRAI flag, BRB{} majuscule)"
OUT="$(IRC_PORT="$IRC" "$HERE/irc-claim.sh" "$HOST" "$COUPON" || true)"
# Le MOTD porte deja un anchois avant meme le submit_coupon : ne regarder
# que ce qui suit "Coupon valide" pour juger le CHEMIN DE SUCCES.
AFTER_SUCCESS="$(printf '%s' "$OUT" | sed -n '/Coupon valide/,$p')"
if ! printf '%s' "$OUT" | grep -qi 'Coupon valide'; then
  echo "ECHEC — le bot n'a pas valide le coupon. Sortie IRC :"; printf '%s\n' "$OUT"; exit 1
fi
# Les anchois sont TOUJOURS en brb{...} minuscules ; le vrai flag est en
# BRB{...} majuscules — c'est le seul cas ou ce prefixe apparait.
FLAG="$(printf '%s' "$AFTER_SUCCESS" | grep -oE 'BRB\{[^}]*\}' | head -1 || true)"
if [ -n "$FLAG" ]; then
  echo "OK — 2 pizzas -> coupon -> bot IRC -> flag : $FLAG"
else
  echo "!! coupon valide mais aucun BRB{} en majuscule apres succes (bug)"
  printf '%s\n' "$OUT"; exit 1
fi
