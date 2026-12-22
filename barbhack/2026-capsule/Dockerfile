# La Capsule — les 7 services (nntp/finger/wais/gopher/gemini/mail/irc)
# dans un seul conteneur. Chacun reste un server.py independant sous
# services/<nom>/ ; run.py les lance tous en sous-process (voir run.py).
FROM python:3.12-slim

# openssl : requis au runtime par services/gemini/server.py (genere le
# certificat TLS auto-signe via `openssl req`, pas via le module ssl seul).
RUN apt-get update && apt-get install -y --no-install-recommends openssl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY services/ /app/services/
COPY run.py /app/run.py

EXPOSE 119 79 210 70 1965 25 110 6667 9 9000

CMD ["python3", "run.py"]
