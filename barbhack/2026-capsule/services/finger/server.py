#!/usr/bin/env python3
"""Minimal Finger server (RFC 1288) for the CTF capsule.

The client sends {Q1} = one CRLF-terminated line. An empty line is the
"list" query (RUIP): we return the known users. A "/W" prefix requests
verbose output; we strip it. Otherwise the token is a username whose
.plan (plans/<user>.txt) we return.
"""
import os
import socketserver
from pathlib import Path

PORT = int(os.environ.get("FINGER_PORT", "79"))
PLANS = Path(__file__).parent / "plans"

# Ordre d'affichage du RUIP (requete vide) : pas alphabetique, mais l'ordre
# "de connexion" façon `who` -- matcha (l'atelier) avant archivist (les
# archives). Les comptes non listes ici suivent, tries par ordre alphabetique.
USER_ORDER = ["matcha", "archivist"]

TOKENS = {
    "__HOST__": os.environ.get("PUBLIC_HOST", "localhost"),
    "__NNTP_PORT__": os.environ.get("NNTP_PORT", "119"),
    "__FINGER_PORT__": str(PORT),
    "__WAIS_PORT__": os.environ.get("WAIS_PORT", "210"),
    "__GOPHER_PORT__": os.environ.get("GOPHER_PORT", "70"),
    "__GEMINI_PORT__": os.environ.get("GEMINI_PORT", "1965"),
}


def render(text: str) -> str:
    for k, v in TOKENS.items():
        text = text.replace(k, v)
    return text


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        line = self.rfile.readline(1024).decode("utf-8", "replace").strip()
        if line.upper().startswith("/W"):
            line = line[2:].strip()
        user = line.split("@", 1)[0].strip()
        if not user:
            known = {p.stem for p in PLANS.glob("*.txt")}
            rest = sorted(known - set(USER_ORDER))
            users = [u for u in USER_ORDER if u in known] + rest
            listing = "Login     Name\n" + "\n".join(
                f"{u:<10}(finger {u}@__HOST__ pour le .plan)" for u in users
            )
            self.wfile.write(render(listing).encode() + b"\r\n")
            return
        plan = PLANS / f"{user}.txt"
        if plan.is_file():
            self.wfile.write(render(plan.read_text()).encode())
        else:
            self.wfile.write(f"finger: {user}: no such user.\r\n".encode())


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Server(("0.0.0.0", PORT), Handler) as srv:
        print(f"finger on 0.0.0.0:{PORT}", flush=True)
        srv.serve_forever()
