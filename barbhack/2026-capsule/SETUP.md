# La Capsule - Setup & Deploiement

| | |
| --- | --- |
| Auteur | matcha |
| Categorie | misc |
| Difficulte | Easy |
| Type | Docker |
| Ports | 119 (NNTP), 79 (finger), 210 (WAIS), 70 (gopher), 1965 (gemini), 25 (SMTP), 110 (POP3), 6667 (IRC), + 9 et 9000 (s'ouvrent dynamiquement sur le process IRC apres un echec - voir [README.md](./README.md)) |
| Flag | `BRB{...}` (rendu par le bot IRC en fin de parcours ; defaut en dur dans `Dockerfile`/`docker-compose.yml`, overridable via l'env `REAL_FLAG`) |

## Description (CTFd)

Une frise chronologique de protocoles oublies, jouable de bout en bout :
NNTP (1986), finger (1971), WAIS (1991), gopher (1991), gemini (2019),
SMTP/POP3 (1982-84) puis IRC (1988). Chaque etape donne les coordonnees de
la suivante - a toi de parler chacun de ces protocoles au `nc`/`openssl`.

Attention : le challenge est truffe de fausses pistes et de faux flags
(`brb{...}`) volontairement trouvables au grep. Un seul est le bon, tout a
la fin, et il ne ressemble pas a ceux que tu croiseras en chemin.

## Fichiers joueurs

- [clients/wais-client.py](./clients/wais-client.py) - seul cadeau distribue : WAIS n'a plus de
  client moderne, ce petit script suffit pour interroger le service `:210`.
  Tous les autres protocoles se jouent au `nc` / `openssl s_client` (boite a
  outils fournie dans le brief joueur, [docs/challenge.md](./docs/challenge.md)).

## Build / run local

```sh
docker build -t brb26-misc-capsule .
docker run --rm \
  -e PUBLIC_HOST=localhost \
  -p 119:119 -p 79:79 -p 210:210 -p 70:70 -p 1965:1965 \
  -p 25:25 -p 110:110 -p 6667:6667 -p 9:9 -p 9000:9000 \
  brb26-misc-capsule
```

Ou, pour le confort local (bind-mount du coupon `./coupon-state` + volume de certs gemini persistant entre rebuilds) :

```sh
PUBLIC_HOST=localhost docker compose up -d --build
./clients/solve.sh localhost   # smoke-test complet
```

Mono-conteneur : les 7 services tournent en sous-process d'un seul process
Python (`run.py`). `PUBLIC_HOST` est injecte dans les indices de chaque etape
pour que la chaine pointe au bon endroit.

### Variables d'environnement (`docker-compose.yml`)

- `PUBLIC_HOST` : hote contacte par les joueurs (defaut `localhost`)
- `NNTP_PORT=119`, `FINGER_PORT=79`, `WAIS_PORT=210`, `GOPHER_PORT=70`, `GEMINI_PORT=1965`
- `SMTP_PORT=25`, `POP3_PORT=110`, `POP3_USER=client`, `POP3_PASS=pizza`
- `IRC_PORT=6667`, `IRC_CHAN=#FR33-P1ZZ4`, `IRC_BOT=p1zz4-b0t`
- `COUPON=P1ZZ4-0BEA6B` (coupon initial, regenere dans `/coupon-state` apres retrait)
- `REAL_FLAG` : flag retourne par le bot IRC (defaut `BRB{F1n4lly_1_d3c1d3_70_ch4ng3_y0u_f0und_7h3_r34l_p1zz4_4nn4n4s_fl4g}`)

## Deploiement (Barbhack 2026)

Manifestes + entree CTFd (`Challenge`, provider Crossplane CTFd) dans
`challenges/capsule/` du depot `Barbhack/2026-gitops`. Mono-conteneur :
chart `web-app` standard (pas de `bundles`). Pour un flag different du
defaut du `Dockerfile`, definir `REAL_FLAG` dans l'env du manifeste K8s.

## Writeup

Solution complete, pas a pas, avec le raisonnement pour deduire le champ
`USER` attendu par le bot IRC (et pourquoi les pieges `ash`/`user.png` sont
des impasses) : voir [README.md](./README.md).
