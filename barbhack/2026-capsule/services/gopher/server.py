#!/usr/bin/env python3
"""Minimal Gopher server (RFC 1436) for the CTF capsule.

A client sends a selector terminated by CRLF. The empty selector returns the
root menu. Menu lines are built from root/menu.txt using a pipe-delimited
"TYPE display|selector" shorthand so we never have to hand-place tabs; the
server fills in host/port and joins with real tabs. .txt selectors are text
(item type 0): dot-stuffed, terminated by a lone "." line. Binary selectors
(.png/.gif) are item type 9/g/I: raw bytes, no dot-stuffing, no terminator --
the client just reads until the connection closes, exactly like a real
gopher download.
"""
import os
import socketserver
from pathlib import Path

PORT = int(os.environ.get("GOPHER_PORT", "70"))
ROOT = Path(__file__).parent / "root"

BINARY_SUFFIXES = {".png": "I", ".gif": "g"}  # extension -> item type

TOKENS = {
    "__HOST__": os.environ.get("PUBLIC_HOST", "localhost"),
    "__NNTP_PORT__": os.environ.get("NNTP_PORT", "119"),
    "__FINGER_PORT__": os.environ.get("FINGER_PORT", "79"),
    "__WAIS_PORT__": os.environ.get("WAIS_PORT", "210"),
    "__GOPHER_PORT__": str(PORT),
    "__GEMINI_PORT__": os.environ.get("GEMINI_PORT", "1965"),
}


def render(text: str) -> str:
    for k, v in TOKENS.items():
        text = text.replace(k, v)
    return text


def build_menu() -> bytes:
    host = TOKENS["__HOST__"]
    port = TOKENS["__GOPHER_PORT__"]
    out = []
    for line in render((ROOT / "menu.txt").read_text()).splitlines():
        if not line or "|" not in line:
            continue
        head, selector = line.split("|", 1)
        itype, display = head[0], head[1:]
        out.append("\t".join([itype + display, selector, host, port]))
    out.append(".")
    return ("\r\n".join(out) + "\r\n").encode()


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        raw = self.rfile.readline(4096)
        selector = raw.decode("utf-8", "replace").strip()
        if selector in ("", "/"):
            self.wfile.write(build_menu())
            return
        target = (ROOT / selector.lstrip("/")).resolve()
        try:
            target.relative_to(ROOT.resolve())
        except ValueError:
            self.wfile.write(b"3Bad selector\t\terror.host\t1\r\n.\r\n")
            return
        if target.is_file() and target.suffix == ".txt" and target.name != "menu.txt":
            body = render(target.read_text())
            self.wfile.write(body.encode())
            self.wfile.write(b"\r\n.\r\n")
        elif target.is_file() and target.suffix in BINARY_SUFFIXES:
            self.wfile.write(target.read_bytes())      # brut : ni dot-stuffing ni "."
        else:
            self.wfile.write(b"3Not found\t\terror.host\t1\r\n.\r\n")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Server(("0.0.0.0", PORT), Handler) as srv:
        print(f"gopher menu on 0.0.0.0:{PORT}", flush=True)
        srv.serve_forever()
