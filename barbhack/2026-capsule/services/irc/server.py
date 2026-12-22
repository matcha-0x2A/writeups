#!/usr/bin/env python3
"""Serveur IRC minimal (RFC 1459 subset) + bot, dernier maillon de la frise.

Le bot vit dans le canal #FR33-P1ZZ4. Tous les brb{...} (minuscules) qu'on
croise sur ce serveur AVANT le succes (MOTD, help, mauvais coupon, commande
inconnue) sont des anchois, comme partout ailleurs dans la capsule. Sur bon
coupon + bon USER, le bot affiche le VRAI flag -- BRB{...} en MAJUSCULES,
seul cas ou ce prefixe apparait -- en clair, une seule fois. Plus de
livraison physique, plus de PIN, plus de TOKEN : le flag EST la recompense.

    submit_coupon <coupon>

Le coupon n'est ni devinable ni greppable : il est REMIS avec la 2e pizza,
par mail (voir le service mail). Tomber sur IRC par hasard ne suffit donc
pas — il faut avoir remonté toute la frise ET commandé ses 3 pizzas.

Jouable au netcat :
    NICK moi
    USER moi 0 * :moi
    JOIN #FR33-P1ZZ4
    PRIVMSG #FR33-P1ZZ4 :submit_coupon P1ZZ4-XXXXXX
"""
import os
import random
import re
import secrets
import socket
import socketserver
import threading
import time

# Bruit de fond du canal : une ligne par personnage
AMBIENT = [
# BLADE RUNNER (1982)
    ("blade-runner", "deckard", "Replicants are like any other machine - they're either a benefit or a hazard."),
    ("blade-runner", "gaff", "It's too bad she won't live! But then again, who does?"),
    ("blade-runner", "rachael", "Have you ever retired a human by mistake?"),
    ("blade-runner", "batty", "All those moments will be lost in time, like tears in rain."),
    ("blade-runner", "pris", "I think, Sebastian, therefore I am."),
    ("blade-runner", "zhora", "Are you for real?"),
    ("blade-runner", "leon", "Let me tell you about my mother."),
    ("blade-runner", "tyrell", "The light that burns twice as bright burns half as long."),
    ("blade-runner", "sebastian", "I make friends. They're toys. My friends are toys. I make them."),
    
    # TRON (1982)
    ("tron", "flynn", "On the other side of the screen, it all looks so easy."),
    ("tron", "tron", "I fight for the users!"),
    ("tron", "mcp", "End of line."),
    ("tron", "sark", "You will each receive an identity disk. Everything you do or learn will be imprinted on this disk."),
    ("tron", "bit", "Yes. No. Yes! Yes! No!"),

    # WARGAMES (1983)
    ("wargames", "joshua", "Greetings, Professor Falken. Shall we play a game?"),
    ("wargames", "falken", "A strange game. The only winning move is not to play."),
    ("wargames", "david", "Is this a game or is it real?"),
    
    # ALIEN (1979)
    ("alien", "ripley", "This is Ripley, last survivor of the Nostromo, signing off."),
    ("alien", "ash", "I admire its purity. A survivor... unclouded by conscience, remorse, or delusions of morality."),
    ("alien", "parker", "Right. Right. If you ain't got a union, you ain't got nothing."),
    
    # THE TERMINATOR (1984)
    ("terminator", "terminator", "I'll be back."),
    ("terminator","kyle", "Come with me if you want to live."),
    ("terminator","sarah", "On your feet, soldier!"),

    # 2001: A SPACE ODYSSEY (1968)
    ("2001-ASO", "hal", "I'm sorry, Dave. I'm afraid I can't do that."),
    ("2001-ASO","dave", "Open the pod bay doors, HAL."),
    ("2001-ASO","hal_logic", "This mission is too important for me to allow you to jeopardize it."),
    ("2001-ASO","floyd", "I'm sure you're all aware of the extremely grave potential for cultural shock."),
    ("2001-ASO","hal_memory", "Daisy, Daisy, give me your answer do. I'm half crazy all for the love of you.")
]
AMBIENT_PERIOD = float(os.environ.get("IRC_AMBIENT_PERIOD", "5"))

# Un canal dedie par film, chacun avec son propre bruit de fond filtre sur
# AMBIENT (meme liste, pas touchee -- juste regroupee par tag). Le canal
# principal (CHAN, plus bas) garde son comportement d'origine : tous les
# films melanges. Reference sur chaque fiche NNTP de rec.arts.movies.
FILM_CHANNELS = {
    "#blade-runner": "blade-runner",
    "#tron": "tron",
    "#wargames": "wargames",
    "#alien": "alien",
    "#terminator": "terminator",
    "#2001-aso": "2001-ASO",
}

PORT = int(os.environ.get("IRC_PORT", "6667"))
SERVER = "capsule.irc"
BOT = os.environ.get("IRC_BOT", "p1zz4-b0t")
CHAN = os.environ.get("IRC_CHAN", "#FR33-P1ZZ4")
COUPON = os.environ.get("COUPON", "P1ZZ4-0BEA6B")
# Deuxieme secret, independant du coupon : le USER (IRC) enregistre doit
# valoir ca (insensible casse/leet, voir norm()). Indice nulle part en
# texte -- seulement dans user-gaff.png sur gopher, bande FLOUE (celle
# qu'une IA lit mal sans traitement, celle qu'un oeil qui plisse/recule
# lit sans effort). La bande NETTE affiche "GAFF" : piege deliberement lu
# trop facilement par une IA/OCR -- GAFF echoue tout autant que n'importe
# quel autre mauvais USER. Bon coupon + mauvais USER = "Repliquant
# demasque" (voir plus bas), pas de flag, ca compte comme reprise (voir
# STRIKE_LIMIT).
USER_KEY = os.environ.get("IRC_USER_KEY", "ripley")

# Coupon partage avec mail (meme fichier, meme volume Docker). mail sert
# TOUJOURS la valeur courante ; irc valide contre elle, et la retire/en
# genere une nouvelle au STRIKE_LIMIT-eme "Repliquant demasque" (voir
# handle_bot_command).
COUPON_STATE_PATH = os.environ.get("COUPON_STATE_PATH", "/coupon-state/coupon.txt")
STRIKE_LIMIT = 4
_strike_lock = threading.Lock()
_strikes = 0


def _seed_coupon_state() -> None:
    if os.path.exists(COUPON_STATE_PATH):
        return
    os.makedirs(os.path.dirname(COUPON_STATE_PATH), exist_ok=True)
    with open(COUPON_STATE_PATH, "w") as f:
        f.write("P1ZZ4-" + secrets.token_hex(3).upper())


def current_coupon() -> str:
    try:
        with open(COUPON_STATE_PATH) as f:
            return f.read().strip() or COUPON
    except OSError:
        return COUPON


def retire_coupon() -> str:
    """Genere un nouveau coupon et l'ecrit dans l'etat partage (ecriture
    atomique : fichier temporaire + os.replace). mail servira cette
    nouvelle valeur des la prochaine 3e livraison."""
    new_coupon = "P1ZZ4-" + secrets.token_hex(3).upper()
    tmp = COUPON_STATE_PATH + ".tmp"
    os.makedirs(os.path.dirname(COUPON_STATE_PATH), exist_ok=True)
    with open(tmp, "w") as f:
        f.write(new_coupon)
    os.replace(tmp, COUPON_STATE_PATH)
    return new_coupon


def register_strike() -> int:
    """Incremente le compteur de 'Repliquant demasque' et le renvoie. Reset
    a 0 des qu'un retrait a lieu (nouveau coupon = nouvelle ardoise)."""
    global _strikes
    with _strike_lock:
        _strikes += 1
        return _strikes


def reset_strikes() -> None:
    global _strikes
    with _strike_lock:
        _strikes = 0


# Deux ports dorment tant que personne ne s'est trompe, et s'ouvrent l'un
# apres l'autre au fil des echecs IRC (coupon faux OU bon coupon/mauvais
# USER) -- un compteur PARTAGE (_fail_count, distinct de _strikes qui ne
# regit que le retrait du coupon) pilote quel port s'ouvre a quel echec :
#   echec n.1 -> AE-35_PORT (9000, "comme HAL" -- le module que HAL
#                annonce a tort comme defaillant dans 2001). Reponse dans
#                le plus pur style HAL : calme, clinique -- et qui ne mene
#                a rien. Impasse assumee, pas un indice.
#   echec n.2 -> DISCARD_PORT (9, RFC 863). Meme esprit : une partie de
#                morpion sans fin, autre impasse assumee (voir NNTP,
#                comp.protocols.rfc, RFC 863).
# Avant son tour, chaque port reste ferme : personne n'ecoute encore dessus.
AE35_PORT = int(os.environ.get("MOTHUR_PORT", "9000"))
AE35_LINES = [
    "SYSTEME OPERATIONNEL. AUCUNE ANOMALIE DETECTEE.",
    "VOTRE REQUETE A ETE NOTEE ET N'APPELLE AUCUNE SUITE.",
]
DISCARD_PORT = 9
DISCARD_LINES_LEN = ((0, 1, 2), (3, 4, 5), (6, 7, 8),
                     (0, 3, 6), (1, 4, 7), (2, 5, 8),
                     (0, 4, 8), (2, 4, 6))

_fail_lock = threading.Lock()
_fail_count = 0
_ae35_started = False
_discard_started = False


def register_failure() -> int:
    """Incremente le compteur d'echecs PARTAGE (coupon faux OU bon coupon/
    mauvais USER), independant de _strikes. Pilote l'ouverture des ports
    impasse (voir register_failure_and_maybe_open)."""
    global _fail_count
    with _fail_lock:
        _fail_count += 1
        return _fail_count


def _ae35_loop() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", AE35_PORT))
    srv.listen(5)
    while True:
        conn, _ = srv.accept()
        try:
            conn.settimeout(4)
            try:
                conn.recv(256)
            except OSError:
                pass
            conn.sendall(("\r\n".join(AE35_LINES) + "\r\n").encode())
        finally:
            conn.close()


def _discard_winner(board):
    for a, b, c in DISCARD_LINES_LEN:
        if board[a] != "." and board[a] == board[b] == board[c]:
            return board[a]
    return None


def _discard_render(board, n):
    rows = ["".join(board[i:i + 3]) for i in (0, 3, 6)]
    grid = "\n".join(" " + " | ".join(row) for row in (list(r) for r in rows))
    return f"PARTIE #{n}\n{grid}\n"


def _discard_loop() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", DISCARD_PORT))
    srv.listen(5)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=_discard_serve_one, args=(conn,), daemon=True).start()


def _discard_serve_one(conn) -> None:
    n = 0
    try:
        while True:
            n += 1
            board = ["."] * 9
            turn = "X"
            w = None
            while w is None and "." in board:
                empties = [i for i, v in enumerate(board) if v == "."]
                board[random.choice(empties)] = turn
                conn.sendall((_discard_render(board, n) + "\n").encode())
                w = _discard_winner(board)
                turn = "O" if turn == "X" else "X"
                time.sleep(0.18)
            verdict = f"{w} GAGNE." if w else "EGALITE."
            conn.sendall((f"{verdict}\n{'=' * 20}\n\n").encode())
            time.sleep(0.9)
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        conn.close()


def start_ae35_once() -> bool:
    global _ae35_started
    with _fail_lock:
        if _ae35_started:
            return False
        _ae35_started = True
    threading.Thread(target=_ae35_loop, daemon=True).start()
    return True


def start_discard_once() -> bool:
    global _discard_started
    with _fail_lock:
        if _discard_started:
            return False
        _discard_started = True
    threading.Thread(target=_discard_loop, daemon=True).start()
    return True



# MAJUSCULES, et c'est contractuel : l'enonce CTFd previent que les `brb{...}`
# minuscules sont des leurres semes partout, et le Challenge le declare en flag
# `static`, donc sensible a la casse. Ce defaut etait en minuscules — le bot
# delivrait alors un flag que CTFd refusait, et la frise devenait injouable au
# dernier metre. Le docker-compose corrigeait la casse, mais le deploiement CTF
# lance l'image seule (chart web-app), sans compose : c'est ce defaut qui sert.
REAL_FLAG = os.environ.get(
    "REAL_FLAG",
    "BRB{F1n4lly_1_d3c1d3_70_ch4ng3_y0u_f0und_7h3_r34l_p1zz4_4nn4n4s_fl4g}",
)
DECOY_WORDS = ["n0p3", "pr3sque", "l0up3", "un3_4utr3_f0is", "pas_c3lui_l4", "r4t3"]


def random_decoy_flag():
    """Un flag bidon DIFFERENT a chaque appel -- meme reponse que le coupon
    soit faux, ou juste que le USER (voir USER_KEY) soit faux. Aucune info
    a glaner en boucle : le format est le seul point commun avec un vrai."""
    return f"brb{{{random.choice(DECOY_WORDS)}_{secrets.token_hex(4)}}}"


def norm(s: str) -> str:
    """Insensible à la casse et au leet : FL4G / flag / F.L.A.G -> 'flag'."""
    return re.sub(r"[^a-z0-9]", "", s.lower()).replace("4", "a").replace("3", "e") \
        .replace("1", "i").replace("0", "o")


class Handler(socketserver.StreamRequestHandler):
    def raw(self, line: str) -> None:
        with self._write_lock:
            self.wfile.write((line + "\r\n").encode("utf-8"))

    def ambient_loop(self, chan: str) -> None:
        # Un seul tour, ordre melange (pas toujours les memes en premier),
        # puis silence : pas de bruit de fond a l'infini tant qu'une
        # connexion reste ouverte (bug signale : ca tournait sans fin des
        # qu'un client restait connecte). Sur un canal-film dedie, le bruit
        # est filtre a ce seul film ; sur le canal principal, tout est
        # melange comme avant.
        tag = FILM_CHANNELS.get(chan.lower())
        pool = [e for e in AMBIENT if e[0] == tag] if tag else AMBIENT
        order = random.sample(pool, k=len(pool))
        for movie, nick, quote in order:
            if self._stop_ambient.wait(AMBIENT_PERIOD):
                return
            try:
                self.raw(f":{nick}!{movie}@capsule PRIVMSG {chan} :{quote}")
            except OSError:
                return

    def numeric(self, code: str, params: str) -> None:
        self.raw(f":{SERVER} {code} {self.nick or '*'} {params}")

    def from_bot(self, target: str, text: str) -> None:
        self.raw(f":{BOT}!bot@capsule PRIVMSG {target} :{text}")

    def bot_reply(self, target: str, text: str) -> None:
        # En PRIVMSG direct au bot, on répond au nick ; sinon au canal.
        dest = self.nick if target.lower() == BOT.lower() else target
        self.from_bot(dest, text)

    def announce_failure_ports(self, target: str) -> None:
        """A chaque echec (coupon faux OU bon coupon/mauvais USER), ouvre
        le port impasse suivant dans l'ordre -- 1er echec : AE-35 (9000,
        HAL) ; 2e echec : discard (9, morpion). Silencieux au-dela."""
        n = register_failure()
        if n == 1 and start_ae35_once():
            self.bot_reply(target, f"[SYSTEM] Un processus s'eveille... "
                                   f"AE-35 ecoute desormais sur :{AE35_PORT}.")
            self.bot_reply(target, f"[SYSTEM] SYS corrompu. "
                                   f"(nc <host> {AE35_PORT})")
        elif n == 2 and start_discard_once():
            self.bot_reply(target, f"[SYSTEM] Un second processus repond, "
                                   f"ailleurs sur le reseau : :{DISCARD_PORT}.")
            self.bot_reply(target, f"[SYSTEM] (nc <host> {DISCARD_PORT})")

    def handle_bot_command(self, target: str, text: str) -> None:
        parts = text.strip().split(None, 1)
        cmd = parts[0].lower() if parts else ""
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd in ("help", "!help", "commands", "aide"):
            self.bot_reply(target, "Salut ! Commandes : help | submit_coupon <coupon>")
            self.bot_reply(target, "Le coupon t'est remis avec ta 2e pizza "
                                   "(par mail). Pas de 2e pizza, pas de coupon.")
            self.bot_reply(target, "Vieille note punaisee au canal : "
                                   "brb{h3lp_c0mm4nd_p1nn3d}")
        elif cmd in ("submit_coupon", "coupon", "!coupon"):
            coupon_now = current_coupon()
            if arg and norm(arg) == norm(coupon_now) and norm(self.user) == norm(USER_KEY):
                # Bon coupon + bon USER : le vrai flag, en clair, une seule fois.
                self.bot_reply(target, "Coupon valide ! Pizza offerte.")
                reset_strikes()
                print(f"[irc] succes {self._subject} nick={self.nick!r}", flush=True)
                self.bot_reply(target, f"Ton flag : {REAL_FLAG}")
            elif arg and norm(arg) == norm(coupon_now):
                # Bon coupon, mauvais USER (voir user-gaff.png sur gopher) :
                # le coupon EST reconnu ici (ca ne se brute-force pas, il
                # faut vraiment avoir fait les 3 pizzas) -- mais le sujet
                # est identifie comme Repliquant. 5 reprises et le coupon
                # est retire ; il en faut un nouveau (nouvelle 2e pizza).
                n = register_strike()
                self.bot_reply(target, "Coupon valide.")
                self.bot_reply(target, "ECHEC : UNABLE TO CLARIFY.")
                self.announce_failure_ports(target)
                if n >= STRIKE_LIMIT:
                    reset_strikes()
                    retire_coupon()
                    self.bot_reply(target, "Votre coupon fait l'objet d'un retrait. "
                                           "You need some new pizza !")
                else:
                    self.bot_reply(target, f"(reprise {n}/{STRIKE_LIMIT} avant retrait du coupon)")
            else:
                # Coupon carrement faux -- MEME reponse que "bon coupon,
                # mauvais USER" ne pourrait jamais donner (voir ci-dessus,
                # la formulation y est deliberement differente : le coupon
                # y est confirme, ici il ne l'est pas). Un flag bidon
                # DIFFERENT a chaque tentative : rien a apprendre en boucle.
                self.bot_reply(target, "Coupon invalide. Il te faut celui remis avec "
                                       "ta pizza (commande par mail).")
                self.bot_reply(target, "Presque ? Tiens, un lot de consolation "
                                       f"(mais ce n'est pas ca) : {random_decoy_flag()}")
                self.announce_failure_ports(target)
        elif cmd:
            self.bot_reply(target, "Commande inconnue. Tape : help")
            self.bot_reply(target, "Fouille pas plus loin, y'a rien : "
                                   "brb{cmd_unkn0wn_n0th1ng_h3r3}")

    def try_register(self) -> None:
        if self.registered or not (self.nick and self.user):
            return
        self.registered = True
        self.numeric("001", ":Bienvenue sur la capsule IRC, " + self.nick)
        self.numeric("002", f":Votre serveur est {SERVER}")
        self.numeric("003", ":Frise chronologique des protocoles oublies")
        self.numeric("004", f"{SERVER} capsule-1.0 o o")
        self.numeric("375", ":- MOTD -")
        self.numeric("372", f":- Le bot {BOT} tient le canal {CHAN}.")
        self.numeric("372", ":- Rejoins-le et tape : help")
        self.numeric("372", ":- Souvenir du sysop, grave dans le motd : "
                            "brb{1rc_m0td_sys0p_s0uv3n1r}")
        self.numeric("376", ":End of MOTD")

    def handle(self) -> None:
        self.nick = ""
        self.user = ""
        # Id de session, juste pour correler les lignes de log ([irc] succes
        # ...) -- pas le nick : deux joueurs peuvent en choisir le meme.
        self._subject = secrets.token_hex(4)
        self.registered = False
        self.channels = set()
        self._write_lock = threading.Lock()
        self._stop_ambient = threading.Event()
        self._ambient_started = set()   # canaux deja lances pour CETTE connexion
        while True:
            raw = self.rfile.readline(8192)
            if not raw:
                return
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            parts = line.split(" ")
            cmd = parts[0].upper()
            args = parts[1:]

            if cmd == "CAP":
                if args and args[0].upper() == "LS":
                    self.raw(f":{SERVER} CAP * LS :")
            elif cmd == "PASS":
                pass
            elif cmd == "NICK":
                self.nick = args[0] if args else self.nick
                self.try_register()
            elif cmd == "USER":
                self.user = args[0] if args else "user"
                self.try_register()
            elif cmd == "PING":
                token = args[0] if args else SERVER
                self.raw(f":{SERVER} PONG {SERVER} {token}")
            elif cmd == "JOIN" and self.registered:
                chan = args[0] if args else CHAN
                self.channels.add(chan)
                self.raw(f":{self.nick}!{self.user}@capsule JOIN {chan}")
                self.numeric("332", f"{chan} :Free pizza & flags — tape: help")
                self.numeric("353", f"= {chan} :{self.nick} @{BOT}")
                self.numeric("366", f"{chan} :End of NAMES")
                self.from_bot(chan, f"Bienvenue {self.nick} ! Tape 'help' ou "
                                    "'submit_coupon <coupon>'.")
                if chan.lower() not in self._ambient_started:
                    self._ambient_started.add(chan.lower())
                    threading.Thread(target=self.ambient_loop, args=(chan,),
                                     daemon=True).start()
            elif cmd == "NAMES" and self.registered:
                chan = args[0] if args else CHAN
                self.numeric("353", f"= {chan} :{self.nick} @{BOT}")
                self.numeric("366", f"{chan} :End of NAMES")
            elif cmd == "PART":
                chan = args[0] if args else ""
                self.channels.discard(chan)
                self.raw(f":{self.nick}!u@capsule PART {chan}")
            elif cmd == "PRIVMSG" and self.registered:
                target = args[0] if args else ""
                text = line.split(" :", 1)[1] if " :" in line else ""
                if target.lower() == BOT.lower() or target in self.channels \
                        or target == CHAN:
                    self.handle_bot_command(target, text)
            elif cmd == "QUIT":
                self._stop_ambient.set()
                self.raw("ERROR :bye")
                return
            elif not self.registered and cmd not in ("NICK", "USER", "CAP", "PASS"):
                self.numeric("451", ":Enregistre-toi d'abord (NICK/USER)")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    _seed_coupon_state()
    with Server(("0.0.0.0", PORT), Handler) as srv:
        print(f"irc on 0.0.0.0:{PORT} (bot {BOT} in {CHAN})", flush=True)
        srv.serve_forever()
