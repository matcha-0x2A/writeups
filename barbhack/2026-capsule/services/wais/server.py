#!/usr/bin/env python3
"""Minimal WAIS / Z39.50-flavoured server (port 210) for the CTF capsule.

Speaks the tiny BER subset defined in ber.py: Init -> Search -> Present.
Real full-text search over a small "capsule" corpus (DOCS below) : chaque
document est tokenise mot par mot, un terme de recherche matche les mots
EXACTS d'un document (fallback en sous-chaine si aucun mot exact), et les
resultats sont classes par frequence du terme -- exactement le principe
(simplifie) du vrai WAIS de 1991 : la pertinence se compte, elle ne se
vote pas (pas de PageRank, pas de citations, juste du TF). Les records sont
rendus en SUTRS (Simple Unstructured Text Record Syntax).

Le document "solaris" est celui qui fait avancer la frise (coordonnees
gopher) ; les autres sont du contenu reel sur WAIS/Z39.50 lui-meme --
matcher dessus est un a-cote, pas un piege.
"""
import os
import re
import socketserver

import ber

PORT = int(os.environ.get("WAIS_PORT", "210"))

TOKENS = {
    "__HOST__": os.environ.get("PUBLIC_HOST", "localhost"),
    "__NNTP_PORT__": os.environ.get("NNTP_PORT", "119"),
    "__FINGER_PORT__": os.environ.get("FINGER_PORT", "79"),
    "__WAIS_PORT__": str(PORT),
    "__GOPHER_PORT__": os.environ.get("GOPHER_PORT", "70"),
    "__GEMINI_PORT__": os.environ.get("GEMINI_PORT", "1965"),
}


def render(text: str) -> str:
    for k, v in TOKENS.items():
        text = text.replace(k, v)
    return text


# Corpus "capsule" : id -> texte (le header WAIS/db/key fait partie du texte
# indexe, comme dans un vrai systeme -- chercher "beacon" ou "capsule" y
# matche donc aussi). Le doc "beacon" est le seul qui avance la frise.
DOCS = {
    "kahle": (
        "Portrait d'archive : Brewster Kahle a co-fonde Wide Area\n"
        "Information Servers (WAIS) en 1991 chez Thinking Machines\n"
        "Corporation, aux cotes de Dow Jones, Apple et KPMG Peat Marwick.\n"
        "L'idee : un moteur de recherche plein texte distribue, avant le\n"
        "Web. Kahle revend WAIS Inc. a AOL en 1995, puis fonde Alexa\n"
        "Internet et l'Internet Archive la meme annee 1996 -- deux\n"
        "projets, une seule obsession : ne rien perdre du reseau.\n\n"
        "Trouve dans les archives : brb{k4hl3_1nt3rn3t_4rch1v3}"
    ),
    "z3950": (
        "Fiche technique : WAIS parle Z39.50-1988, une norme ANSI/NISO\n"
        "nee dans les bibliotheques, pas sur Internet. Z39.50 definit\n"
        "Init, Search, Present -- trois echanges en ASN.1/BER que ce\n"
        "serveur reimplemente en miniature (voir ber.py). Les versions\n"
        "suivantes, Z39.50-1992 puis Z39.50-1995, ajouteront des types\n"
        "de resultats et du tri, mais aucune ne remplacera le plein\n"
        "texte a la maniere WAIS. Aujourd'hui, seuls quelques catalogues\n"
        "de bibliotheques universitaires parlent encore Z39.50.\n\n"
        "Grave dans le catalogue : brb{z3950_1988_bibl10th3qu3}"
    ),
    "sutrs": (
        "Note de syntaxe : les enregistrements que renvoie ce service\n"
        "sont en SUTRS (Simple Unstructured Text Record Syntax) -- du\n"
        "texte brut sans balisage, la syntaxe la plus simple du\n"
        "repertoire Z39.50. L'alternative, GRS-1 (Generic Record\n"
        "Syntax), structure les enregistrements en champs types et\n"
        "permet l'imbrication ; MARC, plus complique encore, sert les\n"
        "catalogues de bibliotheques. SUTRS a ete choisi ici pour la\n"
        "meme raison que finger et gopher avant lui : c'est du texte,\n"
        "ca se lit au nc, pas besoin de parseur.\n\n"
        "Note en marge : brb{sutrs_pl41n_t3xt_w1ns}"
    ),
    "ranking": (
        "Comment ce moteur classe ses resultats : chaque document est\n"
        "indexe mot par mot, et le score d'un document pour un terme\n"
        "donne est le nombre de fois que ce terme y apparait. Plus un\n"
        "mot revient souvent, plus le document remonte. C'est le\n"
        "principe simplifie du vrai WAIS de 1991, bien avant PageRank et\n"
        "ses citations : ici la pertinence se compte, elle ne se vote\n"
        "pas. Cherche 'score' et ce document remonte en tete, precisement\n"
        "parce qu'il repete le mot plusieurs fois -- score, score, score.\n\n"
    ),
    "providers": (
        "Catalogue des fournisseurs WAIS d'origine (1991-1993), pour\n"
        "memoire : Dow Jones News/Retrieval (le fil economique), le\n"
        "Guinness Disc of Records (les records du monde, pas les records\n"
        "WAIS), des depots USDA sur l'agriculture, et bien sur les RFC de\n"
        "l'IETF -- indexees en texte integral avant que quiconque\n"
        "n'invente un moteur de recherche pour le Web. Tu croiseras\n"
        "d'ailleurs des RFC ailleurs dans cette capsule (essaie NNTP,\n"
        "groupe comp.protocols.rfc).\n\n"
    ),
    # -- Distributions Unix de l'epoque : un mini-musee dans la base -------- #
    # Six systemes, un melange sys V (solaris, xenix, aix) / BSD (sunos4, bsd)
    # plus un troisieme camp (irix, sys V+BSD chez SGI). Mots-cles volontaires
    # qui remontent aussi le sommaire "distros" : solaris, sys, systeme, unix.
    "solaris": (
        "Souvenir personnel, poste par un ancien de la salle machine : ma\n"
        "toute premiere commande sur un Sun Ultra 10 (UltraSPARC-IIi\n"
        "300MHz, Solaris 8 fraichement installe) a ete 'man man'. Question\n"
        "idiote, reflexe de debutant : est-ce que la commande man se\n"
        "documente elle-meme ? Reponse : oui, evidemment -- depuis System V\n"
        "Release 4 (SVR4, alias 'sys V' dans le jargon de comptoir), man\n"
        "EST sa propre page de man. Elle liste les sections (1 commandes,\n"
        "4 fichiers de conf, 5 formats, 7 divers, 8 administration),\n"
        "explique MANPATH, et rappelle que man cherche d'abord dans\n"
        "/usr/share/man puis dans chaque /opt/*/man declare.\n"
        "L'Ultra 10 avait la pire carte video jamais vendue par Sun (PGX8),\n"
        "mais l'OS, lui, a tenu sept ans sans un seul reboot impromptu.\n"
        "man man man man -- la boucle se referme sur elle-meme, a l'infini\n"
        "si on veut vraiment perdre son apres-midi. Un systeme Unix qui\n"
        "documente sa propre commande de documentation n'a plus besoin de\n"
        "grand-chose d'autre.\n\n"
        "Après man, il a découvert gopher (1991), n'hésite pas a le suivre.\n"
    ),
    "sunos4": (
        "SunOS 4.1.x (1990-1994), le dernier Unix Sun avant le grand\n"
        "schisme. Base sur BSD, avec le Virtual File System de Sun (NFS y\n"
        "est ne), un noyau que les administrateurs de l'epoque decrivaient\n"
        "comme previsible : ifconfig, /etc/rc.local qu'on remplissait a la\n"
        "main, ps aux qui fonctionnait comme partout ailleurs dans le monde\n"
        "BSD. La transition vers Solaris 2 (SVR4) en 1992 a ete vecue par\n"
        "beaucoup comme une perte, pas un progres.\n\n"
    ),
    "irix": (
        "IRIX, l'Unix de Silicon Graphics, tourne sur les stations MIPS :\n"
        "Indigo, Indigo2, O2, Onyx. Sa signature visuelle, c'est\n"
        "l'interface 4Dwm et le gestionnaire de fichiers en icones cubiques\n"
        "-- et surtout OpenGL, invente chez SGI pour ces machines avant de\n"
        "devenir un standard ouvert en 1992. Jurassic Park (1993) a ete\n"
        "monte sur des stations IRIX ; le film a fait plus pour la\n"
        "notoriete de SGI que n'importe quelle campagne marketing. IRIX 6.5\n"
        "(1998) sera la derniere grande version : le marche des stations\n"
        "graphiques dediees s'effondrera face aux cartes 3D pour PC.\n\n"
    ),
    "aix": (
        "AIX, l'Unix d'IBM (base sys V, comme Solaris), tourne sur RS/6000\n"
        "puis sur les serveurs POWER. Sa particularite technique la plus\n"
        "citee : LVM (Logical Volume Manager), qui permettait de\n"
        "redimensionner et deplacer des volumes de stockage a chaud des le\n"
        "debut des annees 1990 -- une avance de dix ans sur LVM2 sous\n"
        "Linux. AIX a aussi popularise SMIT, une surcouche menu qui\n"
        "GENERAIT la commande shell equivalente a l'ecran avant de\n"
        "l'executer : la meilleure facon jamais trouvee d'apprendre les\n"
        "options en ligne de commande sans les deviner.\n\n"
    ),
    "xenix": (
        "Xenix, port sys V (Unix System V) par Microsoft pour processeurs\n"
        "8086/80286, licencie a SCO (Santa Cruz Operation) qui en fera son\n"
        "produit phare sous le nom SCO UNIX puis SCO OpenServer. Dans les\n"
        "annees 1980, avant Linux, Xenix/SCO etait -- de loin -- l'Unix le\n"
        "plus installe au monde, rien que par le volume de PC compatibles\n"
        "vendus avec. Microsoft revendra ses parts a SCO en 1987. SCO\n"
        "poursuivra ensuite une bataille judiciaire celebre contre IBM et\n"
        "Linux dans les annees 2000, sur la base de ce meme code herite.\n\n"
    ),
    "bsd": (
        "Le proces qui a failli tuer le BSD libre : en 1992, AT&T/USL\n"
        "poursuit BSDi et l'universite de Berkeley, affirmant que BSD Net/2\n"
        "contient du code System V proprietaire. Le litige gele la sortie\n"
        "de code BSD librement redistribuable pendant deux ans -- pile la\n"
        "fenetre pendant laquelle un etudiant finlandais nomme Linus\n"
        "Torvalds ecrit son propre noyau plutot que d'attendre. L'affaire\n"
        "se conclut en 1994, mais le mal est fait : 386BSD (1992) se\n"
        "scinde en NetBSD et FreeBSD (1993), OpenBSD suivra en 1995.\n\n"
    ),
    "distros": (
        "Sommaire du musee Unix de la capsule : six systemes, une seule\n"
        "famille, aucun survivant sous son nom d'origine. Chaque systeme\n"
        "est un choix architectural, pas une marque -- la moitie sys V\n"
        "(heritiers directs d'AT&T System V), l'autre moitie BSD.\n\n"
        "  Solaris    -- sys V chez Sun (SVR4) ; man se documente lui-meme\n"
        "                (cherche 'man')\n"
        "  SunOS 4    -- le dernier Sun sous BSD, avant le schisme SVR4\n"
        "  Xenix/SCO  -- sys V par Microsoft, l'Unix le plus installe\n"
        "                avant Linux\n"
        "  AIX        -- IBM, sys V + POWER, LVM en 1990 dix ans avant\n"
        "                tout le monde\n"
        "  IRIX       -- SGI, MIPS, OpenGL, la station de Jurassic Park\n"
        "  BSD        -- le proces AT&T/USL qui a laisse la place a Linux\n\n"
        "Cherche chaque nom individuellement pour le dossier complet ; ce\n"
        "sommaire n'est qu'un index, pas un raccourci.\n\n"
    ),
}

_TOKEN_RE = re.compile(r"[a-zà-öø-ÿ0-9]+")


def tokenize(text: str) -> list:
    return _TOKEN_RE.findall(text.lower())


def build_index() -> dict:
    """term -> {doc_id: occurrences}, pour un score par frequence (TF)."""
    idx = {}
    for doc_id, text in DOCS.items():
        header = f"WAIS record  |  db=capsule  |  key={doc_id}"
        for tok in tokenize(header + "\n" + text):
            idx.setdefault(tok, {})[doc_id] = idx.setdefault(tok, {}).get(doc_id, 0) + 1
    return idx


INDEX = build_index()


def record(doc_id: str, score: int) -> str:
    header = (f"WAIS record  |  db=capsule  |  key={doc_id}  |  score={score}\n"
              + "-" * 43 + "\n")
    return render(header + DOCS[doc_id])


class Handler(socketserver.StreamRequestHandler):
    def send(self, data: bytes) -> None:
        self.wfile.write(data)
        self.wfile.flush()

    def search(self, term: str):
        term = term.lower().strip()
        if not term:
            return [self.no_hits(term)]

        exact = INDEX.get(term, {})              # doc_id -> occurrences
        ranked = sorted(exact.items(), key=lambda kv: (-kv[1], kv[0]))

        if not ranked:                             # repli : sous-chaine dans un mot indexe
            subs = sorted({t for t in INDEX if term in t})
            hit_docs = {}
            for t in subs:
                for doc_id, n in INDEX[t].items():
                    hit_docs[doc_id] = hit_docs.get(doc_id, 0) + n
            ranked = sorted(hit_docs.items(), key=lambda kv: (-kv[1], kv[0]))

        if not ranked:
            return [self.no_hits(term)]
        return [record(doc_id, score) for doc_id, score in ranked]

    def no_hits(self, term: str) -> str:
        sample = ", ".join(sorted(DOCS))
        return (
            "WAIS: aucun document.\n"
            f"Base 'capsule'. Termes indexes (echantillon) : {sample}.\n"
        )

    def handle(self) -> None:
        results = []
        while True:
            raw = ber.recv_apdu(self.request)
            if not raw:
                return
            tag = raw[0] & 0x1F
            _, value, _ = ber.parse(raw, 0)
            fields = dict(ber.parse_all(value))

            if tag == 20:  # InitRequest
                self.send(ber.apdu(
                    21,
                    ber.field_int(1, 1),                # result = accept
                    ber.field_str(2, "capsule WAIS"),   # implementationName
                ))
            elif tag == 22:  # SearchRequest: [1]=db, [2]=term
                term = fields.get(2, b"").decode("utf-8", "replace")
                results = self.search(term)
                self.send(ber.apdu(23, ber.field_int(1, len(results))))
            elif tag == 24:  # PresentRequest: [1]=count
                want = ber.dec_int(fields.get(1, b"")) or len(results)
                recs = b"".join(
                    ber.field_str(2, r) for r in results[:want]
                )
                self.send(ber.apdu(25, ber.tlv(ber.ctx(1, True), recs)))
            else:
                return


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Server(("0.0.0.0", PORT), Handler) as srv:
        print(f"wais on 0.0.0.0:{PORT} — {len(DOCS)} document(s), "
              f"{len(INDEX)} terme(s) indexe(s)", flush=True)
        srv.serve_forever()
