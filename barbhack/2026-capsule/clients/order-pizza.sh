#!/usr/bin/env bash
# Commande des pizzas par mail et relève la dernière livraison.
#   ./clients/order-pizza.sh [host] [nb_pizzas]
# L'OFFRE (renvoi vers IRC) se débloque TOUTES LES 2 pizzas : par défaut on en
# commande 2, avec un même expéditeur (unique par exécution), pour tomber pile
# sur le multiple de 2. Ports/creds surchargeables : SMTP_PORT POP3_PORT
# POP3_USER POP3_PASS.
set -euo pipefail

HOST="${1:-localhost}"
N="${2:-2}"
SMTP="${SMTP_PORT:-25}"
POP3="${POP3_PORT:-110}"
USER="${POP3_USER:-client}"
PASS="${POP3_PASS:-pizza}"
FROM="joueur-$$-${RANDOM}@chez.moi"          # même expéditeur pour tout le run
PIZZAS=(Fugazzeta Ligure Amatriciana Gorgonzola)

# 1) commander N pizzas (même MAIL FROM -> le compteur s'accumule)
for i in $(seq 1 "$N"); do
  P="${PIZZAS[$(( (i-1) % ${#PIZZAS[@]} ))]}"
  printf 'HELO client\r\nMAIL FROM:<%s>\r\nRCPT TO:<pizza@capsule.lan>\r\nDATA\r\nSubject: ORDER\r\npizza: %s\r\n.\r\nQUIT\r\n' \
    "$FROM" "$P" | nc -q2 "$HOST" "$SMTP" >/dev/null
done

# 2) relève la dernière livraison en POP3
LAST="$(printf 'USER %s\r\nPASS %s\r\nSTAT\r\nQUIT\r\n' "$USER" "$PASS" \
  | nc -q2 "$HOST" "$POP3" | awk '/^\+OK [0-9]+ [0-9]+/{n=$2} END{print n+0}')"
[ "${LAST:-0}" -lt 1 ] && LAST=1

printf 'USER %s\r\nPASS %s\r\nRETR %s\r\nQUIT\r\n' "$USER" "$PASS" "$LAST" \
  | nc -q2 "$HOST" "$POP3"
