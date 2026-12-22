#!/usr/bin/env python3
"""Minimal NNTP server (RFC 977 / 3977 subset) for the CTF capsule.

Enough of the reader protocol to browse from telnet, nc, or a real newsreader:
GROUP / ARTICLE / HEAD / BODY / STAT / NEXT / LAST / LIST / LIST NEWSGROUPS /
LISTGROUP / CAPABILITIES / MODE READER / QUIT.

Un sous-dossier de articles/ = un newsgroup ; son nom EST le nom du groupe.
Les articles sont articles/<groupe>/<n>.txt en RFC-822 (en-tetes, ligne vide,
corps) ; le numero vient du nom de fichier. Un articles/<groupe>/desc.txt
optionnel (une ligne) alimente LIST NEWSGROUPS. Les .txt numerotes restes a
plat dans articles/ sont rattaches au groupe par defaut (compat).

Seul net.capsule.announce porte la frise. Les autres groupes sont du decor
d'epoque : RFC du 1er avril, folklore Unix. Aucun ne donne le pas suivant.
"""
import os
import socketserver
from pathlib import Path

PORT = int(os.environ.get("NNTP_PORT", "119"))
ARTICLES = Path(__file__).parent / "articles"
GROUP = "net.capsule.announce"

TOKENS = {
    "__HOST__": os.environ.get("PUBLIC_HOST", "localhost"),
    "__NNTP_PORT__": str(PORT),
    "__FINGER_PORT__": os.environ.get("FINGER_PORT", "79"),
    "__WAIS_PORT__": os.environ.get("WAIS_PORT", "210"),
    "__GOPHER_PORT__": os.environ.get("GOPHER_PORT", "70"),
    "__GEMINI_PORT__": os.environ.get("GEMINI_PORT", "1965"),
}


def render(text: str) -> str:
    for k, v in TOKENS.items():
        text = text.replace(k, v)
    return text


def load_dir(d: Path) -> dict:
    arts = {}
    for f in d.glob("*.txt"):
        if f.stem.isdigit():
            arts[int(f.stem)] = render(f.read_text())
    return dict(sorted(arts.items()))


def load_groups() -> dict:
    """{groupe: {"arts": {num: texte}, "desc": str}}, groupe par defaut en tete."""
    groups = {}
    flat = load_dir(ARTICLES)
    if flat:
        groups[GROUP] = {"arts": flat, "desc": "La capsule temporelle des protocoles oublies"}
    for d in sorted(p for p in ARTICLES.iterdir() if p.is_dir()):
        arts = load_dir(d)
        if not arts:
            continue
        desc = ""
        if (d / "desc.txt").is_file():
            desc = render((d / "desc.txt").read_text()).strip().splitlines()[0]
        if d.name in groups:                       # sous-dossier > fichiers a plat
            groups[d.name]["arts"].update(arts)
            groups[d.name]["desc"] = desc or groups[d.name]["desc"]
        else:
            groups[d.name] = {"arts": arts, "desc": desc}
    # Le groupe d'entree en tete : c'est lui que LIST doit montrer en premier.
    return dict(sorted(groups.items(), key=lambda kv: (kv[0] != GROUP, kv[0])))


class Handler(socketserver.StreamRequestHandler):
    def send(self, line: str) -> None:
        self.wfile.write((line + "\r\n").encode("utf-8"))

    def send_multiline(self, text: str) -> None:
        for line in text.replace("\r\n", "\n").split("\n"):
            if line.startswith("."):
                line = "." + line  # dot-stuffing
            self.wfile.write((line + "\r\n").encode("utf-8"))
        self.send(".")

    # -- etat courant ------------------------------------------------------ #
    @property
    def arts(self) -> dict:
        return self.groups.get(self.group, {}).get("arts", {})

    @property
    def nums(self) -> list:
        return list(self.arts)

    def mid(self, group: str, num: int) -> str:
        short = group.rsplit(".", 1)[-1]
        return f"<capsule-{short}-{num}@{TOKENS['__HOST__']}>"

    def split_article(self, num: int):
        raw = self.arts[num]
        head, _, body = raw.partition("\n\n")
        return head.strip("\n"), body.strip("\n")

    def handle(self) -> None:
        self.groups = load_groups()
        self.group = GROUP if GROUP in self.groups else next(iter(self.groups), "")
        self.current = self.nums[0] if self.nums else None
        self.send("201 capsule NNTP service ready (no posting)")
        while True:
            raw = self.rfile.readline(4096)
            if not raw:
                return
            parts = raw.decode("utf-8", "replace").strip().split()
            if not parts:
                continue
            cmd, args = parts[0].upper(), parts[1:]
            if cmd == "QUIT":
                self.send("205 closing connection")
                return
            elif cmd == "CAPABILITIES":
                self.send_multiline("101 Capabilities list:\nVERSION 2\nREADER\nLIST ACTIVE NEWSGROUPS")
            elif cmd == "MODE":
                self.send("201 Reader mode, posting prohibited")
            elif cmd == "LIST":
                self.do_list(args)
            elif cmd == "LISTGROUP":
                self.do_listgroup(args)
            elif cmd == "GROUP":
                self.do_group(args)
            elif cmd in ("ARTICLE", "HEAD", "BODY", "STAT"):
                self.do_fetch(cmd, args)
            elif cmd == "NEXT":
                self.do_step(+1)
            elif cmd == "LAST":
                self.do_step(-1)
            elif cmd == "HELP":
                self.send_multiline("100 commands:\n GROUP LISTGROUP ARTICLE HEAD BODY "
                                    "STAT NEXT LAST LIST QUIT\n"
                                    " (LIST seul = groupes actifs, "
                                    "LIST NEWSGROUPS = avec descriptions)")
            else:
                self.send("500 unknown command")

    # -- commandes --------------------------------------------------------- #
    def do_list(self, args):
        kind = args[0].upper() if args else "ACTIVE"
        if kind == "NEWSGROUPS":
            self.send("215 descriptions in form 'group description'")
            self.send_multiline("\n".join(
                f"{g}\t{d['desc']}" for g, d in self.groups.items()))
        elif kind == "ACTIVE":
            self.send("215 list of newsgroups follows")
            rows = []
            for g, d in self.groups.items():
                nums = list(d["arts"])
                rows.append(f"{g} {nums[-1]} {nums[0]} n")
            self.send_multiline("\n".join(rows))
        else:
            self.send("501 unsupported LIST keyword")

    def do_group(self, args):
        name = args[0] if args else ""
        if name in self.groups and self.groups[name]["arts"]:
            self.group = name
            self.current = self.nums[0]
            self.send(f"211 {len(self.nums)} {self.nums[0]} {self.nums[-1]} {name}")
        else:
            self.send("411 no such newsgroup")

    def do_listgroup(self, args):
        if args:
            if args[0] not in self.groups:
                self.send("411 no such newsgroup")
                return
            self.group = args[0]
            self.current = self.nums[0] if self.nums else None
        if not self.nums:
            self.send("412 no newsgroup selected")
            return
        self.send(f"211 {len(self.nums)} {self.nums[0]} {self.nums[-1]} {self.group}")
        self.send_multiline("\n".join(str(n) for n in self.nums))

    def resolve(self, args):
        if not args:
            return self.current
        tok = args[0]
        if tok.startswith("<"):
            for g, d in self.groups.items():          # les Message-ID sont globaux
                for n, raw in d["arts"].items():
                    if f"Message-ID: {tok}" in raw or self.mid(g, n) == tok:
                        self.group = g
                        return n
            return None
        return int(tok) if tok.isdigit() else None

    def do_fetch(self, cmd, args):
        num = self.resolve(args)
        if num is None or num not in self.arts:
            self.send("423 no such article")
            return
        self.current = num
        head, body = self.split_article(num)
        mid = self.mid(self.group, num)
        if cmd == "STAT":
            self.send(f"223 {num} {mid}")
        elif cmd == "HEAD":
            self.send(f"221 {num} {mid}")
            self.send_multiline(head)
        elif cmd == "BODY":
            self.send(f"222 {num} {mid}")
            self.send_multiline(body)
        else:  # ARTICLE
            self.send(f"220 {num} {mid}")
            self.send_multiline(head + "\n\n" + body)

    def do_step(self, delta):
        if self.current is None:
            self.send("420 no current article")
            return
        i = self.nums.index(self.current) + delta
        if 0 <= i < len(self.nums):
            self.current = self.nums[i]
            self.send(f"223 {self.current} {self.mid(self.group, self.current)}")
        else:
            self.send("421 no next article" if delta > 0 else "422 no previous article")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Server(("0.0.0.0", PORT), Handler) as srv:
        groups = load_groups()
        print(f"nntp on 0.0.0.0:{PORT} — {len(groups)} groupe(s): "
              + ", ".join(groups), flush=True)
        srv.serve_forever()
