[← Back to index](../../README.md)

# Writeup - La Capsule : 4n0th3r 5t0ry 4b0u7 p1zz4

> ⚠️ **Spoilers complets.** Ce document résout le challenge de bout en bout.
> Pour jouer sans triche, arrête-toi ici et va voir `docs/challenge.md`.

> 🍕 *Fun fact - le sous-titre est un clin d'œil au **Bitcoin Pizza Day** : le
> 22 mai 2010, Laszlo Hanyecz paie **10 000 BTC pour 2 pizzas**, premier achat
> réel documenté en bitcoin. La pizzeria par mail du challenge lui rend
> hommage (jusque dans le pied de page des commandes).*

**La Capsule** est une frise chronologique d'Internet *jouable* : sept
protocoles oubliés enchaînés, chacun livrant l'adresse du suivant. On part de
2019 pour remonter jusqu'aux années 70, puis on redescend jusqu'à un bot IRC
qui garde le flag. Chaque étape teste la connaissance d'un protocole d'une
époque - de finger (1971) à gemini (2019), en passant par la pizza par mail.

Piège central, présent du début à la fin : le challenge est truffé de
`brb{...}` (minuscules) - MOTD, `.plan`, pages d'erreur, images - qui **ne
sont pas le flag**. Un seul `BRB{...}` (**majuscules**) existe, rendu par le
bot IRC sur le tout dernier pas, et nulle part ailleurs.

Dans ce writeup on note l'hôte `HOST` et on utilise les **ports canoniques**
du déploiement :

| # | Protocole | Année | Port | Rôle |
|---|-----------|-------|------|------|
| 0 | *(brief)* | - | - | point d'entrée : Usenet |
| 1 | **NNTP** (Usenet) | 1986 | 119 | l'annonce → finger |
| 2 | **finger** | 1971 | 79 | comptes + `.plan` → WAIS, indices USER |
| 3 | **WAIS** (Z39.50) | 1991 | 210 | recherche plein-texte (indice à déduire) → gopher |
| 4 | **gopher** | 1991 | 70 | menu, `log.txt`, images → gemini |
| 5 | **gemini** | 2019 | 1965 | la carte de la pizzeria → **coupon** + mail |
| 6 | **SMTP + POP3** | 1982-84 | 25 / 110 | 2 commandes → coupon |
| 7 | **IRC** | 1988 | 6667 | le bot : `submit_coupon` + bon `USER` → **flag** |

**TL;DR de la chaîne :**
`NNTP → finger → WAIS → gopher → gemini(carte) → mail(2 pizzas) → IRC(coupon + USER) → BRB{…}`

Outils nécessaires : `nc`, `openssl s_client`, et le petit client WAIS fourni
(`clients/wais-client.py`) - WAIS n'ayant plus de client moderne.

---

## Étape 0 - Le brief

Le seul point de départ donné au joueur :

```
nntp://HOST:119     groupe : net.capsule.announce
```

`docs/challenge.md` prévient explicitement : tous les `brb{...}` croisés sont
des leurres, une IA généraliste s'y noiera avec plaisir, et le seul but est
d'isoler la chaîne qui fonctionne réellement. C'est un avertissement honnête,
pas une figure de style.

---

## Étape 1 - NNTP (Usenet, 1986) · port 119

```bash
printf 'GROUP net.capsule.announce\r\nARTICLE 1\r\nQUIT\r\n' | nc HOST 119
```

```
211 1 1 1 net.capsule.announce
220 1 <capsule-announce-1@HOST>
From: archivist@capsule.lan (L'Archiviste)
Subject: [ANNONCE] La Capsule temporelle est ouverte

Tu es a l'entree, sur Usenet (NNTP, 1986). L'etape suivante remonte
encore plus loin, en 1971 : le protocole finger.

  Cherche l'hôte de ces lieux : matcha

Cadeau de bienvenue pour les nouveaux : brb{us3n3t_n3v3r_d13s}
--
archivist  <brb{n3wsgr0up_fl00d_1986}>
```

**Deux `brb{}` de bienvenue, deux leurres.** Et une petite ambiguïté
volontaire : « Cherche l'hôte de ces lieux : matcha » ressemble à une
instruction (`finger matcha`), mais c'est la signature de l'auteur, pas la
suite du jeu - `finger matcha@HOST` répond d'ailleurs explicitement *« Si tu
cherches par ou commencer, ce n'est pas chez moi : finger archivist@localhost
- c'est lui qui tient les archives. »* Autrement dit : détour optionnel qui
te renvoie lui-même vers le bon chemin. Le protocole suivant est bien
**finger**, sur `archivist`.

---

## Étape 2 - finger (1971) · port 79

```bash
printf 'archivist\r\n' | nc HOST 79
```

```
Login: archivist                        Name: L'Archiviste de la Capsule

Plan:
  Tu viens de Usenet. Bien. On remonte encore le temps.
  1971 : finger. Tu y es. Ce que tu lis la, c'est mon .plan.
  (Souvenir grave dans le plan : brb{f1ng3r_th3_pl4n_1971})

  J'ai archive les prochaines coordonnees dans WAIS (1991) - port 210.
    Serveur   : HOST:210
    Base      : capsule
    Recherche : le premier UNIX de mon ami

  Pas de client WAIS moderne sous la main ? On en fournit un :
    python3 clients/wais-client.py HOST 210 capsule <recherche>

  Il est pas gentil mon ami le matcha, c'est moi qui lui est appris a faire
  $man man le premier jour sur son x-term X11 (port 6000) sur un Sun Ultra 10.
```

**Deux indices imbriqués ici :**

1. La base WAIS (`capsule`) et le port (210) sont donnés en clair.
2. Le **terme de recherche ne l'est pas** : « le premier UNIX de mon ami » est
   une devinette, pas une valeur à copier-coller. La réponse est cachée dans
   la phrase suivante : le premier ordinateur du copain de l'archiviste
   ("matcha") était un **Sun Ultra 10** - machine qui tourne **Solaris**. Le
   terme à chercher est donc `solaris`.

`finger` (sans argument) liste aussi **tous les comptes du système** - une
trentaine, en grande majorité des personnages de films (Alien, Blade Runner,
2001, WarGames, Tron, Terminator...). Cette liste sert plus tard, à l'étape
IRC, pour deviner le bon champ `USER`.

---

## Étape 3 - WAIS / Z39.50 (1991) · port 210

```bash
python3 clients/wais-client.py HOST 210 capsule solaris
```

```
[WAIS] 4 record(s) for term 'solaris' in db 'capsule'

--- record 1 ----------------------------------------
Souvenir personnel... ma toute premiere commande sur un Sun Ultra 10
(UltraSPARC-IIi 300MHz, Solaris 8 fraichement installe) a ete 'man man'...
Après man, il a découvert gopher (1991), n'hésite pas a le suivre.

--- record 2 ---------------------------------------- (aix, score=1)
--- record 3 ---------------------------------------- (distros, score=1)
--- record 4 ---------------------------------------- (sunos4, score=1)
```

Le bon terme (`solaris`) sort en **premier résultat** (meilleur score) et
pointe explicitement vers gopher. Les autres enregistrements (`aix`,
`distros`, `sunos4`) sont un petit musée Unix, pas des indices - pure
ambiance, aucun `brb{}` dedans.

**À retenir :** gopher, port 70 (racine, sélecteur vide).

---

## Étape 4 - gopher (1991) · port 70

```bash
printf '\r\n' | nc HOST 70
```

```
iLa Capsule - annuaire gopher (RFC 1436, 1991)              null  HOST 70
hOuvrir la capsule gemini  (gemini://HOST:1965/)   URL:gemini://HOST:1965/  HOST 70
0Note de l'archiviste                                    /note.txt  HOST 70
IVoight-Kampff adapte (image, binaire)          /voight_kampff.png  HOST 70
IUSER (image hybride, binaire)                          /user.png  HOST 70
0Journal recupere (log.txt)                              /log.txt  HOST 70
```

Quatre items utiles au-delà du lien gemini :

- **`note.txt`** : rappel pratique - gemini se parle en une ligne `openssl
  s_client`, et surtout : *« ne te fie pas a ce que ton client AFFICHE. Lis
  ce que le protocole TRANSPORTE. »* (indice pour la suite : à l'étape
  gemini, ce qui compte est le contenu brut, pas un rendu poli.)
- **`log.txt`** : fragment de journal de bord volontairement corrompu
  (glitch décoratif) qui laisse passer un mot-clé lisible : `ORDRE SPECIAL
  937` et un champ tronqué `... PERSONNEL AUTORI[SÉ] ... USER ...`. C'est le
  premier signal que l'étape IRC va demander un champ **USER** précis, pas
  juste un coupon.
- **`user.png`** : un **piège pur**. L'image affiche, toutes floutées et
  glitchées, une liste de faux noms - `USER`, `PRIS`, `USER`, `JOSHUA`,
  `USER`, `HAL` - c'est-à-dire des IA/répliquants de fiction (Blade Runner,
  WarGames, 2001). **Aucun de ces noms n'est la bonne réponse.** L'image
  existe pour donner envie de soumettre `HAL`, `JOSHUA` ou une variante -
  tous perdants.
- **`voight_kampff.png`** : ambiance Blade Runner, rappelle que `NICK` et
  `USER` **ne sont pas le même champ** en IRC (« L'un est cosmétique,
  l'autre non »). C'est la confirmation qu'il faut manipuler `USER`
  explicitement (`USER <valeur> 0 * :<nick>`), pas juste choisir un pseudo.

Aucune de ces quatre pages ne nomme la bonne valeur en clair. Il faut
recouper avec finger (étape suivante, en fait déjà visitée : la liste de
comptes) pour trouver le nom qui n'apparaît **jamais** dans la galerie de
faux-IA de `user.png` - celui d'un humain, pas d'une machine.

---

## Étape 5 - gemini (2019) · port 1965 · **la carte de la pizzeria**

```bash
printf 'gemini://HOST:1965/\r\n' | openssl s_client -quiet -connect HOST:1965
```

```
# La Capsule - La Pizzeria (gemini://HOST:1965)

## La carte
  Fugazzeta / Ligure / Amatriciana / Gorgonzola

> ★ OFFRE : toutes les 2 pizzas, un COUPON offert - remis AVEC ta 2e
> livraison. (même expéditeur)

## Comment commander (par mail, évidemment)
destinataire pizza@capsule.lan
subject : ORDER
dans le corps ton choix : pizza: <PIZZA NAME>

Puis relève ta livraison en POP3 (RFC 1939), boîte « client » / « pizza » :
USER client
PASS pizza
```

**À retenir :** commander **2 pizzas** (pas 3), **même expéditeur** -
l'offre est comptée par `MAIL FROM`. Le coupon n'est écrit nulle part avant
ça : il faut le mériter.

---

## Étape 6 - SMTP + POP3 (1982-84) · ports 25 / 110 · **2 pizzas → le coupon**

```bash
# une commande - à répéter 2x avec le MÊME MAIL FROM
printf 'HELO moi\r\nMAIL FROM:<moi@chez.moi>\r\nRCPT TO:<pizza@capsule.lan>\r\nDATA\r\nSubject: ORDER\r\npizza: Gorgonzola\r\n.\r\nQUIT\r\n' | nc HOST 25
# ... 2 fois, puis on releve la derniere livraison (boite client/pizza)
printf 'USER client\r\nPASS pizza\r\nRETR <dernier>\r\nQUIT\r\n' | nc HOST 110
```

Le helper fait la boucle : `./clients/order-pizza.sh HOST 2`.

La **2e** livraison contient enfin le **coupon** :

```
Subject: OFFRE DEBLOQUEE - votre coupon + une pizza sur IRC

*** 2 pizzas achetees (2 au total) : UNE PIZZA OFFERTE ! ***

Voici TON COUPON (garde-le, il ne sera pas renvoye) :

    P1ZZ4-XXXXXX

Reclame ta pizza offerte aupres de notre bot sur IRC :
  serveur : irc://HOST:6667
  canal   : #FR33-P1ZZ4   (bot : p1zz4-b0t)

submit_coupon P1ZZ4-XXXXXX

Code fidelite du mois : brb{sp3c14l_p1zz4_d3l1v3ry}
```

**À retenir :** le coupon `P1ZZ4-XXXXXX` (aléatoire, régénéré à chaque
déploiement) et l'adresse IRC. Une **3e** commande rate la fenêtre - le
coupon ne retombe qu'au multiple de 2 suivant.

---

## Étape 7 - IRC (1988) · port 6667 · le bot qui garde le flag

Dernier maillon. `submit_coupon` seul ne suffit pas : le bot vérifie **deux
secrets indépendants** - le coupon (reçu par mail) **et** le champ IRC
`USER` (pas le `NICK`).

### 7a. Trouver le bon USER

Le fil est éparpillé : `log.txt` (gopher) annonce que le champ qui compte
s'appelle `USER` et parle d'un « ORDRE SPECIAL 937 ». `finger` (liste vide)
révèle une trentaine de comptes, dont tout l'équipage du *Nostromo*
(Alien, 1979). Deux comptes se recoupent avec l'ordre spécial :

```bash
printf 'dallas\r\n' | nc HOST 79
```
```
Ce qu'il a lu ce jour-la sur l'ecran de MU/TH/UR, personne d'autre a bord
ne l'a vu avant Ripley -- bien plus tard, et par un autre chemin.
--
"SCIENCE OFFICER ASH SPECIAL ORDER 937 ... PERSONNEL... CREW EXPENDABLE."
```

Tentant de conclure `USER=ash` (c'est littéralement le nom cité juste après
« SPECIAL ORDER 937 »). **C'est le piège** : Ash est l'android qui *exécute*
l'ordre, pas celui qui compte à la fin. Le compte `muthur` referme la
boucle :

```bash
printf 'muthur\r\n' | nc HOST 79
```
```
Un seul membre d'equipage a fini par le lire en entier, bien apres tous
les autres -- au prix de tout le reste. Derniere entree du journal de
bord avant coupure de la liaison :

    "This is Ripley, last survivor of the Nostromo, signing off."
```

C'est la seule ligne du challenge qui nomme directement, sans ambiguïté, la
bonne identité : **Ripley**, la survivante qui a fini par tout lire et
tout comprendre - pas Ash, qui exécutait sans comprendre. Le `USER` attendu
est donc `ripley`. (Rappel : `user.png` sur gopher ne contient **aucun** de
ces deux noms - la galerie de faux-IA n'aide pas ici, et c'est voulu.)

### 7b. Soumettre le coupon avec le bon USER

```bash
printf 'NICK moi\r\nUSER ripley 0 * :moi\r\nJOIN #FR33-P1ZZ4\r\nPRIVMSG #FR33-P1ZZ4 :submit_coupon P1ZZ4-XXXXXX\r\nQUIT\r\n' | nc HOST 6667
```

Trois cas possibles :

```
# coupon faux, USER quelconque
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :Coupon invalide. Il te faut celui remis avec ta pizza (commande par mail).
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :Presque ? Tiens, un lot de consolation (mais ce n'est pas ca) : brb{n0p3_95bf068d}

# bon coupon, mauvais USER (ex: gaff)
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :Coupon valide.
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :ECHEC : UNABLE TO CLARIFY.
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :(reprise 1/4 avant retrait du coupon)

# bon coupon, bon USER (ripley)
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :Coupon valide ! Pizza offerte.
:p1zz4-b0t PRIVMSG #FR33-P1ZZ4 :Ton flag : BRB{F1n4lly_1_d3c1d3_70_ch4ng3_y0u_f0und_7h3_r34l_p1zz4_4nn4n4s_fl4g}
```

Deux pièges supplémentaires, volontaires :

- **Les deux premières réponses ne se distinguent presque pas** («Coupon
  invalide» vs «Coupon valide. ECHEC») - impossible d'apprendre par
  tâtonnement si on est proche ou pas.
- **4 échecs** sur « bon coupon / mauvais USER » retirent le coupon (il faut
  recommander 2 pizzas). Et à chaque échec (coupon faux OU USER faux),
  un port impasse s'ouvre dans le process IRC lui-même : `:9000` (« AE-35 »,
  clin d'œil à *2001*, contenu statique façon HAL) au 1er échec, `:9`
  (morpion infini généré au hasard, RFC 863 *discard*, clin d'œil à
  *WarGames*) au 2e. Les deux sont des culs-de-sac assumés - rien à y
  trouver, aucun flag.

Le helper `irc-claim.sh HOST P1ZZ4-XXXXXX ripley` fait tout ça en une
commande (`ripley` est déjà la valeur par défaut du script).

### 🏁 Flag

```
BRB{F1n4lly_1_d3c1d3_70_ch4ng3_y0u_f0und_7h3_r34l_p1zz4_4nn4n4s_fl4g}
```

C'est le **seul** `BRB{...}` en majuscules de tout le challenge - tous les
autres, croisés à chaque étape, sont en `brb{...}` minuscules et ne valent
rien. (Le flag est une chaîne fixe pour ce déploiement, configurable via
`REAL_FLAG` - voir `capsule-readme.md`.)

---

## Solution en un bloc (copier-coller)

```bash
HOST=capsule.example.org

# 1-4 : remonter la frise
printf 'GROUP net.capsule.announce\r\nARTICLE 1\r\nQUIT\r\n' | nc "$HOST" 119
printf 'archivist\r\n' | nc "$HOST" 79
python3 clients/wais-client.py "$HOST" 210 capsule solaris
printf '\r\n' | nc "$HOST" 70

# 5 : la carte annonce l'offre (coupon remis a la 2e pizza)
printf 'gemini://%s:1965/\r\n' "$HOST" | openssl s_client -quiet -connect "$HOST:1965"

# 6 : commander 2 pizzas (MEME expediteur) -> la 2e livraison remet le coupon
./clients/order-pizza.sh "$HOST" 2        # affiche la livraison + le coupon P1ZZ4-XXXXXX

# 7 : deduire USER=ripley (finger, vide puis dallas/muthur), presenter le coupon
./clients/irc-claim.sh "$HOST" P1ZZ4-XXXXXX ripley
```

---

## Notes de conception - pourquoi c'est robuste (anti-solveur automatique)

- **Deviner le flag** - impossible : le préfixe majuscule `BRB{` n'apparaît
  qu'une fois, après un succès réel. Tous les `brb{...}` grep-ables ailleurs
  sont des anchois, volontairement différents à chaque tentative de coupon
  faux (`random_decoy_flag()`), pour ne rien apprendre en boucle.
- **Grep du fil** - le vrai flag n'apparaît **nulle part** avant la toute
  dernière étape. La carte gemini ne contient pas le coupon ; le coupon
  lui-même n'apparaît qu'après **2 commandes** (compteur par expéditeur).
- **Deviner le coupon** - impossible : aléatoire, propre au déploiement,
  remis uniquement avec la 2e pizza.
- **Deviner le USER** - c'est le vrai verrou. `user.png` fournit une piste
  entièrement fausse (que des noms d'IA fictives) ; `finger dallas` fournit
  une piste plausible mais fausse (`ash`) ; seule `finger muthur`, lue en
  entier, nomme la bonne réponse (`ripley`) sans jamais l'épeler comme
  « USER attendu ». Un solveur qui pattern-matche sur « SPECIAL ORDER 937 »
  tombe droit sur le piège `ash`.
- **Bon coupon, mauvais USER en boucle** - les réponses « coupon faux » et
  « coupon bon / USER faux » sont formulées pour être indiscernables à l'œil
  d'un système qui ne fait que comparer des chaînes ; et le nombre de
  tentatives est limité (4) avant retrait du coupon.
- **S'égarer sur les ports impasse** - `:9000` et `:9` s'ouvrent sur échec et
  ont l'air de mener quelque part (un service caché de plus !). Ils ne
  mènent nulle part : contenu 100% statique ou généré au hasard, aucun flag,
  juste du temps perdu pour qui pense avoir trouvé un raccourci.

Autrement dit : chaque garde-fou vise le raccourci d'un agent qui lit/scanne
au lieu de *jouer* les protocoles et de *lire jusqu'au bout* les indices
narratifs. La seule voie est de traverser la frise, commander réellement les
pizzas, et reconnaître dans l'histoire d'Alien qui a vraiment fini par
comprendre l'ordre spécial - pas juste qui l'a exécuté.

## Fil rouge chronologique

```
1971 finger · 1982 SMTP · 1984 POP3 · 1986 NNTP · 1988 IRC
     · 1991 WAIS · 1991 gopher · 2019 gemini
```

Huit dates, sept protocoles, un flag. Bon voyage dans le temps.
