#!/usr/bin/env python3
"""Service e-mail de la capsule : la pizzeria qui livre par mail.

Un seul process, deux protocoles d'époque (ils partagent la même boîte, d'où
le regroupement) :

  * SMTP (RFC 821, 1982) sur :25  — on ENVOIE sa commande de pizza.
  * POP3 (RFC 1939, 1984) sur :110 — on RELÈVE sa livraison.

À la réception d'une commande, un « livreur » dépose un mail de livraison dans
la boîte POP3. L'OFFRE (le renvoi vers le bot IRC) n'est débloquée que TOUTES
LES 2 pizzas : le compteur est par expéditeur (MAIL FROM), l'offre tombe quand
son total est un multiple de 2. Commander une 3e pizza rate la fenêtre — il
faut remonter jusqu'à 4. La livraison ne donne jamais le flag ni le coupon.
"""
import os
import re
import secrets
import socketserver
import threading

SMTP_PORT = int(os.environ.get("SMTP_PORT", "25"))
POP3_PORT = int(os.environ.get("POP3_PORT", "110"))
HOST = os.environ.get("PUBLIC_HOST", "localhost")
POP3_USER = os.environ.get("POP3_USER", "client")
POP3_PASS = os.environ.get("POP3_PASS", "pizza")
IRC_PORT = os.environ.get("IRC_PORT", "6667")
IRC_CHAN = os.environ.get("IRC_CHAN", "#FR33-P1ZZ4")
IRC_BOT = os.environ.get("IRC_BOT", "p1zz4-b0t")
# Le coupon est REMIS avec la 2e pizza (pas devinable, pas dans la carte).
# Aleatoire au premier demarrage du container (voir _seed_coupon_state),
# PAS la valeur statique COUPON -- celle-ci ne sert plus que de repli si
# l'etat partage est illisible. irc peut ensuite le "retirer" (5x mauvais
# USER sur bon coupon) et en regenerer un nouveau : on lit donc TOUJOURS
# l'etat partage a la livraison, jamais une valeur figee.
COUPON = os.environ.get("COUPON", "P1ZZ4-0BEA6B")
COUPON_STATE_PATH = os.environ.get("COUPON_STATE_PATH", "/coupon-state/coupon.txt")


def _seed_coupon_state() -> None:
    if os.path.exists(COUPON_STATE_PATH):
        return
    os.makedirs(os.path.dirname(COUPON_STATE_PATH), exist_ok=True)
    with open(COUPON_STATE_PATH, "w") as f:
        f.write("P1ZZ4-" + secrets.token_hex(3).upper())


def current_coupon() -> str:
    """Coupon EN COURS : peut differer de COUPON si irc l'a retire/regenere."""
    try:
        with open(COUPON_STATE_PATH) as f:
            return f.read().strip() or COUPON
    except OSError:
        return COUPON

# Boîte partagée SMTP -> POP3 (une seule, mono-locataire : suffisant pour le
# CTF). ORDERS compte les commandes par expéditeur pour l'offre "toutes les 2".
MAILBOX = []
ORDERS = {}
LOCK = threading.Lock()

# Clin d'oeil a Bitcoin Pizza Day (22 mai 2010, 10 000 BTC pour 2 pizzas).
BTC_WINK = (
    "-- \n"
    "Chez nous la pizza se paie en devise forte, pas en 10 000 unites d'une\n"
    "monnaie magique comme ce pauvre Laszlo H. un certain 22 mai 2010.\n"
    "Code fidelite du mois : brb{sp3c14l_p1zz4_d3l1v3ry}\n"
)


def deliver(order_text: str, sender: str) -> None:
    """Fabrique le mail de livraison. L'offre (renvoi vers le bot IRC) n'est
    debloquee que toutes les 2 pizzas (compteur par expediteur). Aucune
    livraison ne donne le flag ni le coupon."""
    pizza = "votre pizza"
    for line in order_text.splitlines():
        low = line.lower()
        if low.startswith("pizza:") or low.startswith("commande:"):
            pizza = line.split(":", 1)[1].strip() or pizza
            break

    with LOCK:
        ORDERS[sender] = ORDERS.get(sender, 0) + 1
        count = ORDERS[sender]
    remaining = (2 - count % 2) % 2

    if remaining == 0:
        coupon = current_coupon()
        subject = "OFFRE DEBLOQUEE — votre coupon + une pizza sur IRC"
        body = (
            f"Voici {pizza}. Bon appetit !\n\n"
            f"*** 2 pizzas achetees ({count} au total) : UNE PIZZA OFFERTE ! ***\n\n"
            f"Voici TON COUPON (garde-le, il ne sera pas renvoye) :\n\n"
            f"    {coupon}\n\n"
            "Reclame ta pizza offerte aupres de notre bot sur IRC :\n"
            f"  serveur : irc://{HOST}:{IRC_PORT}\n"
            f"  canal   : {IRC_CHAN}   (bot : {IRC_BOT})\n\n"
            "Rejoins le canal et presente ton coupon :\n"
            f"  submit_coupon {coupon}\n\n"
            "Le bot ne connait que 'help' et 'submit_coupon'.\n\n"
            + BTC_WINK
        )
    else:
        subject = "Votre livraison"
        body = (
            f"Voici {pizza}. Bon appetit !\n\n"
            f"Commande n°{count}. L'offre, c'est toutes les 2 pizzas.\n\n"
            + BTC_WINK
        )

    msg = (
        "From: pizzaiolo@capsule.lan (La Pizzeria de la Capsule)\r\n"
        "To: client@capsule.lan\r\n"
        f"Subject: {subject}\r\n"
        "\r\n"
        + body.replace("\n", "\r\n")
    )
    with LOCK:
        MAILBOX.append(msg)


# --------------------------------------------------------------------------- #
# SMTP
# --------------------------------------------------------------------------- #
class SMTPHandler(socketserver.StreamRequestHandler):
    def reply(self, s: str) -> None:
        self.wfile.write((s + "\r\n").encode("utf-8"))

    def handle(self) -> None:
        self.reply("220 capsule.lan Pizzeria SMTP (RFC 821) prete a prendre commande")
        in_data = False
        data_lines = []
        mail_from = "anon"
        while True:
            raw = self.rfile.readline(65536)
            if not raw:
                return
            if in_data:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line == ".":
                    in_data = False
                    deliver("\n".join(data_lines), mail_from)
                    data_lines = []
                    self.reply("250 Commande acceptee. Livraison en POP3 "
                               f"({HOST}:{POP3_PORT}, USER {POP3_USER})")
                    continue
                data_lines.append(line[1:] if line.startswith("..") else line)
                continue

            cmd = raw.decode("utf-8", "replace").strip()
            verb = cmd.split(" ", 1)[0].upper() if cmd else ""
            if verb in ("HELO", "EHLO"):
                self.reply(f"250 capsule.lan bonjour, {cmd[len(verb):].strip()}")
            elif verb == "MAIL":
                m = re.search(r"<([^>]*)>", cmd)
                mail_from = (m.group(1) if m else cmd[4:].strip()).lower() or "anon"
                self.reply("250 OK (expediteur note)")
            elif verb == "RCPT":
                self.reply("250 OK (pizzaiolo prevenu)")
            elif verb == "DATA":
                self.reply("354 Dictez votre commande, terminez par un point seul")
                in_data = True
            elif verb == "RSET":
                data_lines = []
                self.reply("250 OK")
            elif verb == "NOOP":
                self.reply("250 OK")
            elif verb == "VRFY":
                self.reply("252 On prend toute commande")
            elif verb == "QUIT":
                self.reply("221 A bientot")
                return
            else:
                self.reply("500 Commande inconnue")


# --------------------------------------------------------------------------- #
# POP3
# --------------------------------------------------------------------------- #
class POP3Handler(socketserver.StreamRequestHandler):
    def reply(self, s: str) -> None:
        self.wfile.write((s + "\r\n").encode("utf-8"))

    def send_multiline(self, text: str) -> None:
        for line in text.split("\r\n"):
            self.wfile.write(((".." + line[1:] if line.startswith(".") else line)
                              + "\r\n").encode("utf-8"))
        self.reply(".")

    def handle(self) -> None:
        self.reply("+OK capsule.lan Pizzeria POP3 (RFC 1939) - vos livraisons")
        authed = False
        user_ok = False
        while True:
            raw = self.rfile.readline(4096)
            if not raw:
                return
            parts = raw.decode("utf-8", "replace").strip().split(" ")
            cmd = parts[0].upper() if parts and parts[0] else ""
            arg = parts[1] if len(parts) > 1 else ""

            if cmd == "USER":
                user_ok = (arg == POP3_USER)
                self.reply("+OK" if user_ok else "-ERR utilisateur inconnu")
            elif cmd == "PASS":
                authed = user_ok and (arg == POP3_PASS)
                self.reply("+OK boite ouverte" if authed else "-ERR identifiants refuses")
            elif cmd == "CAPA":
                self.send_multiline("Capabilities:\r\nUSER\r\nUIDL\r\nTOP")
            elif not authed:
                self.reply("-ERR authentifiez-vous (USER/PASS)")
            elif cmd == "STAT":
                with LOCK:
                    n = len(MAILBOX)
                    size = sum(len(m) for m in MAILBOX)
                self.reply(f"+OK {n} {size}")
            elif cmd == "LIST":
                with LOCK:
                    box = list(MAILBOX)
                if arg:
                    i = int(arg)
                    if 1 <= i <= len(box):
                        self.reply(f"+OK {i} {len(box[i-1])}")
                    else:
                        self.reply("-ERR pas de message")
                else:
                    self.reply(f"+OK {len(box)} messages")
                    self.send_multiline("\r\n".join(
                        f"{i+1} {len(m)}" for i, m in enumerate(box)))
            elif cmd == "UIDL":
                with LOCK:
                    box = list(MAILBOX)
                self.reply("+OK")
                self.send_multiline("\r\n".join(
                    f"{i+1} livraison{i+1}" for i in range(len(box))))
            elif cmd == "RETR":
                with LOCK:
                    box = list(MAILBOX)
                i = int(arg) if arg.isdigit() else 0
                if 1 <= i <= len(box):
                    self.reply(f"+OK {len(box[i-1])} octets")
                    self.send_multiline(box[i-1])
                else:
                    self.reply("-ERR pas de message (avez-vous commande ?)")
            elif cmd == "TOP":
                with LOCK:
                    box = list(MAILBOX)
                i = int(arg) if arg.isdigit() else 0
                if 1 <= i <= len(box):
                    head = box[i-1].split("\r\n\r\n", 1)[0]
                    self.reply("+OK")
                    self.send_multiline(head)
                else:
                    self.reply("-ERR pas de message")
            elif cmd in ("DELE", "RSET", "NOOP"):
                self.reply("+OK")
            elif cmd == "QUIT":
                self.reply("+OK a bientot")
                return
            else:
                self.reply("-ERR commande inconnue")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    _seed_coupon_state()
    smtp = Server(("0.0.0.0", SMTP_PORT), SMTPHandler)
    pop3 = Server(("0.0.0.0", POP3_PORT), POP3Handler)
    print(f"smtp on 0.0.0.0:{SMTP_PORT} / pop3 on 0.0.0.0:{POP3_PORT}", flush=True)
    threading.Thread(target=smtp.serve_forever, daemon=True).start()
    pop3.serve_forever()


if __name__ == "__main__":
    main()
