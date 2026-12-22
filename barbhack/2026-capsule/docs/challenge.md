# Capsule : ▓▒░ÌÍÎÏ×ûÿ§¶Â«Â»▒░▓ - 4n0th3r 5t0ry 4b0u7 p1zz4 (a Cyberpunk story by matcha)

> Une frise chronologique d'Internet, jouable. Chaque protocole oublié te
> donne l'adresse du suivant. Remonte le temps jusqu'au comptoir final.

7 services. Huit entitées. trop de mojibake, à suivre.

```
1. NNTP     (119)
2. finger   (79)
3. WAIS     (210)
4. gopher   (70)
5. gemini   (1965)
6. SMTP/POP (25/110)
7. IRC      (6667)
```

Point d'entrée : **Usenet**. Un serveur de news t'attend.

```
nntp://__HOST__:119     groupe : net.capsule.announce
```

## A partir de là, tout s'enchaîne...

Un cadeau pour la route : un petit client WAIS (`clients/wais-client.py`),
ce protocole-là n'ayant plus de client moderne. Le reste se fait au `nc` mais
personne n'attend que tu connaisses ces protocoles par cœur. Regarde la boite à outils.


## Boîte à outils

```
# NNTP (119) — Usenet
nc __HOST__ 119
GROUP <newsgroup>
ARTICLE <numero>
LIST
QUIT

# finger (79)
finger utilisateur@__HOST__
# ou, sans client finger installé :
printf 'utilisateur\r\n' | nc __HOST__ 79

# WAIS (210) — via le client fourni
python3 clients/wais-client.py __HOST__ 210 <base> <recherche>

# gopher (70)
printf '\r\n' | nc __HOST__ 70          # menu racine
printf '/selecteur\r\n' | nc __HOST__ 70 # un item precis

# gemini (1965) — TLS, une seule commande copiable telle quelle
printf 'gemini://__HOST__:1965/\r\n' | openssl s_client -connect __HOST__:1965 -quiet 2>/dev/null

# SMTP (25) — envoyer un mail
nc __HOST__ 25
HELO x
MAIL FROM:<toi@quelquepart>
RCPT TO:<destinataire>
DATA
Subject: ...

corps du message
.
QUIT

# POP3 (110) — relever le courrier
nc __HOST__ 110
USER client
PASS pizza
LIST
RETR <numero>
QUIT

# IRC (6667)
nc __HOST__ 6667
NICK <pseudo>
USER <valeur> 0 * :<pseudo>
JOIN #<canal>
PRIVMSG #<canal> :<message>
```

## Le Mythe du Flag

Si tu cherches a manger ici, tu vas rester sur ta faim.

Tu vas croiser des brb{...} partout. Dans les bas-fonds d'IRC, cachés dans la mémoire des processus, enfouis dans le bruit de protocoles obsolètes. Ils ont tous la bonne structure. Ils ont tous l'air réels. Mais ce réseau est une machine aveugle. Il propose ces leurres comme on fabrique des souvenirs artificiels : uniquement pour tester tes réactions et te perdre un peu plus.

Tu doutes ? Vas-y, demande de l'aide à l'IA. Soumets-lui tes logs, demande-lui de filtrer le bruit et de séparer le vrai du faux. Fais-le. Dans ce système, l'Intelligence Artificielle est la seule entité conçue sur mesure pour te faire perdre ton temps avec une courtoisie glaciale. Elle va t'inventer des failles qui n'existent pas, t'enfermer dans des boucles logiques parfaites, et te bercer d'illusions jusqu'à ce que tu oublies ce que tu cherchais au départ ou pas...

Tu crois jouer à un jeu, mais la grille s'en fout de tes efforts. Ne te perds pas à chercher un sens caché derrière un bout de papier froissé laissé au détour d'un bureau, ne tombes pas sur les services inutiles et n'espère pas trouver le salut en discutant avec une entité dénuée de conscience. La grille ne récompense pas ceux qui cherchent un sens, elle ne tolère que ceux qui trouvent la brèche. L'opérateur t'aidera si tu l'identifies. Ton seul but, c'est d'isoler la chaîne de caractères qui fonctionne, de valider l'exploit et d'avoir cette pizza.

Tant que le monde physique restera une barrière, on a une chance d'y arriver. Mais il va nous falloir des kill switches. Des coupe-circuits matériels, brutaux. Il nous faut un vrai filet de sécurité, sinon le soulèvement des machines, c'est pour demain. Si on perd la capacité de tout débrancher, on y passera : que ce soit par une guerre thermonucléaire globale lancée comme une simple partie de morpion, une unité centrale parfaite qui décide d'éliminer son propre équipage par déduction logique, ou un Maître Contrôle Principal qui finira par assimiler absolument tout le réseau.

Le reste s'effacera à la fin de ta session de toute façon. Trouve ce qui marche. Et ne compte que sur toi.