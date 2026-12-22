#!/usr/bin/env python3
"""Minimal Gemini server (spec v0.16.x) for the CTF capsule.

Speaks just enough of the protocol: read one CRLF-terminated request line
(an absolute gemini:// URL), reply with a status line "20 <meta>\r\n"
followed by the body. TLS is mandatory in Gemini, so we always wrap in SSL.
"""
import os
import socket
import ssl
import subprocess
import sys
from pathlib import Path

# La capsule gemini est la vitrine de la pizzeria : la carte + comment
# commander par mail. Le flag lui-meme n'est plus ici (il est livre en QR par
# le service mail sur commande du supplement FL4G).

HOST = "0.0.0.0"
PORT = int(os.environ.get("GEMINI_PORT", "1965"))
CAPSULE = Path(__file__).parent / "capsule"
CERT_DIR = Path(os.environ.get("CERT_DIR", "/certs"))
CERT = CERT_DIR / "cert.pem"
KEY = CERT_DIR / "key.pem"

TOKENS = {
    "__HOST__": os.environ.get("PUBLIC_HOST", "localhost"),
    "__NNTP_PORT__": os.environ.get("NNTP_PORT", "119"),
    "__FINGER_PORT__": os.environ.get("FINGER_PORT", "79"),
    "__WAIS_PORT__": os.environ.get("WAIS_PORT", "210"),
    "__GOPHER_PORT__": os.environ.get("GOPHER_PORT", "70"),
    "__GEMINI_PORT__": str(PORT),
    "__SMTP_PORT__": os.environ.get("SMTP_PORT", "25"),
    "__POP3_PORT__": os.environ.get("POP3_PORT", "110"),
    "__POP3_USER__": os.environ.get("POP3_USER", "client"),
    "__POP3_PASS__": os.environ.get("POP3_PASS", "pizza"),
}


def render(text: str) -> str:
    for k, v in TOKENS.items():
        text = text.replace(k, v)
    return text


def ensure_cert() -> None:
    if CERT.exists() and KEY.exists():
        return
    CERT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", str(KEY), "-out", str(CERT), "-days", "3650",
            "-subj", f"/CN={TOKENS['__HOST__']}",
        ],
        check=True,
    )


def path_for(url: str) -> Path:
    # Strip scheme/authority, keep the path component.
    rest = url
    if "://" in rest:
        rest = rest.split("://", 1)[1]
        rest = rest.split("/", 1)[1] if "/" in rest else ""
    rest = rest.split("?", 1)[0].strip("/")
    if not rest or rest.endswith("/"):
        rest += "index.gmi"
    return (CAPSULE / rest).resolve()


def handle(conn: ssl.SSLSocket) -> None:
    data = b""
    while b"\r\n" not in data and len(data) < 2048:
        chunk = conn.recv(1024)
        if not chunk:
            return
        data += chunk
    url = data.split(b"\r\n", 1)[0].decode("utf-8", "replace").strip()
    target = path_for(url)
    try:
        target.relative_to(CAPSULE.resolve())
    except ValueError:
        conn.sendall(b"59 Bad request\r\n")
        return
    if not target.is_file():
        conn.sendall(b"51 Not found\r\n")
        return
    body = render(target.read_text(encoding="utf-8"))
    conn.sendall(b"20 text/gemini; charset=utf-8\r\n")
    conn.sendall(body.encode("utf-8"))


def main() -> None:
    ensure_cert()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(CERT), keyfile=str(KEY))
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(16)
    print(f"gemini capsule on {HOST}:{PORT}", file=sys.stderr, flush=True)
    while True:
        raw, addr = srv.accept()
        try:
            with ctx.wrap_socket(raw, server_side=True) as conn:
                handle(conn)
        except (ssl.SSLError, OSError):
            pass
        finally:
            try:
                raw.close()
            except OSError:
                pass


if __name__ == "__main__":
    main()
