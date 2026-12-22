#!/usr/bin/env bash
# Réclame le flag auprès du bot IRC en présentant le coupon.
#   ./clients/irc-claim.sh [host] [coupon] [user]
# Rejoint le canal, envoie submit_coupon <coupon>, et affiche la réponse du bot.
# Le champ USER doit valoir "ripley" (indice : user.png sur gopher -- la
# galerie SKYNET/JOSHUA/BATTY/MCP est un pur piege, aucune IA n'est un
# humain ; le panneau MOTHER en bas, seul element en couleur, affiche un
# faux terminal de bord qui designe "OFFICIER RIPLEY" comme personnel
# autorise) -- bon coupon + mauvais USER = anchois, pas de flag.
# Defaut : ripley. Ports/canal surchargeables : IRC_PORT IRC_CHAN.
set -euo pipefail

HOST="${1:-localhost}"
COUPON="${2:-P1ZZ4-0BEA6B}"
IRC_USER="${3:-ripley}"
PORT="${IRC_PORT:-6667}"
CHAN="${IRC_CHAN:-#FR33-P1ZZ4}"

printf 'NICK joueur\r\nUSER %s 0 * :joueur\r\nJOIN %s\r\nPRIVMSG %s :submit_coupon %s\r\nQUIT\r\n' \
  "$IRC_USER" "$CHAN" "$CHAN" "$COUPON" | nc -q3 "$HOST" "$PORT"
