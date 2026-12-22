#!/usr/bin/env python3
"""Lance les 7 services de la capsule dans un seul process/conteneur.

Chaque service reste un script independant sous services/<nom>/server.py
(chacun resout deja ses propres fichiers via Path(__file__).parent, donc
aucun n'a besoin d'un cwd particulier). Ce script se contente de les
demarrer en sous-process, de leur transmettre l'environnement (deja herite
via subprocess.Popen), et d'arreter tout le monde proprement sur SIGTERM/
SIGINT ou si l'un d'eux meurt (au lieu de laisser tourner un service en
moins sans que personne ne s'en aperçoive).
"""
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVICES = ["nntp", "finger", "wais", "gopher", "gemini", "mail", "irc"]

procs: list[tuple[str, subprocess.Popen]] = []
_stopping = False


def start_all() -> None:
    for name in SERVICES:
        path = os.path.join(HERE, "services", name, "server.py")
        p = subprocess.Popen([sys.executable, path])
        print(f"[run] {name} demarre (pid={p.pid})", flush=True)
        procs.append((name, p))


def stop_all(*_args) -> None:
    global _stopping
    if _stopping:
        return
    _stopping = True
    print("[run] arret en cours...", flush=True)
    for name, p in procs:
        if p.poll() is None:
            p.terminate()
    for name, p in procs:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            print(f"[run] {name} ne repond pas, kill -9", flush=True)
            p.kill()
    sys.exit(0)


def main() -> None:
    signal.signal(signal.SIGTERM, stop_all)
    signal.signal(signal.SIGINT, stop_all)
    start_all()
    while True:
        time.sleep(1)
        for name, p in procs:
            ret = p.poll()
            if ret is not None:
                print(f"[run] {name} s'est arrete (code {ret}) -- arret de tout le monde", flush=True)
                stop_all()


if __name__ == "__main__":
    main()
