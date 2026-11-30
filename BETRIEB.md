# AG-Wahl in der Schule betreiben

Ziel: Die App läuft auf dem Schulserver und ist unter `https://agwahl.oegym.de`
erreichbar. Anmeldung über `https://sso.oegym.de` (Realm `ucs`, Client `agwahl`).

```
Browser ──https──▶ nginx der Schule (agwahl.oegym.de, mit Schul-Anmeldung)
                        │  leitet weiter an
                        ▼
              Schulserver 10.25.10.100: gunicorn auf 127.0.0.1:8000 ──▶ Django
                        │
                        └── Login/Userinfo ──▶ sso.oegym.de (Keycloak)
```

## 1. Vorher mit dem Admin klären

| Frage | Warum |
|---|---|
| Leitet der nginx für `agwahl.oegym.de` an `10.25.10.100:8000` weiter (oder wohin)? | Davon hängt ab, wo gunicorn lauschen muss. |
| Wer darf `/static/` und `/media/` auf dem nginx einrichten? | Mit `DJANGO_DEBUG=0` liefert Django keine Dateien mehr aus. |
| Im Keycloak-Client `agwahl`: Redirect-URI `https://agwahl.oegym.de/*` und Post-Logout-Redirect-URI `https://agwahl.oegym.de/*` | Ohne passende Adresse lehnt Keycloak den Login ab. |
| Neues Client-Secret erzeugen lassen | Das alte stand in einem Chat. |
| Liefert die Userinfo `groups` und `ucsschoolRole`? | Daraus kommen Rolle und Klasse. |
| Wie heißen Oberstufen-Gruppen (z. B. `OEG-Q1`)? | Werden bisher nicht als Klasse erkannt, siehe `accounts/roles.py`. |
| Datenschutz: Dürfen Namen, Klassen und AG-Fotos gespeichert werden? | Schülerdaten; mit der Schulleitung klären. |

## 2. Auf dem Server einrichten (Linux)

```bash
sudo apt install python3-venv git
git clone https://github.com/L1onm4n/ag-wahl.git /opt/agwahl
cd /opt/agwahl
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env && chmod 600 .env   # dann ausfüllen, siehe unten
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py test activities  # sollte "OK" melden
```

`.env` für den Betrieb:

```
DJANGO_SECRET_KEY=<neu erzeugen, siehe .env.example>
DJANGO_DEBUG=0
KEYCLOAK_BASE_URL=https://sso.oegym.de
KEYCLOAK_REALM=ucs
OIDC_CLIENT_ID=agwahl
OIDC_CLIENT_SECRET=<vom Keycloak-Admin>
APP_PUBLIC_URL=https://agwahl.oegym.de
```

Für viele gleichzeitige Nutzer besser PostgreSQL statt SQLite: Datenbank anlegen
und `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` in `.env` setzen.

## 3. Dauerhaft starten (systemd)

`/etc/systemd/system/agwahl.service`:

```ini
[Unit]
Description=AG-Wahl
After=network.target

[Service]
User=agwahl
WorkingDirectory=/opt/agwahl
ExecStart=/opt/agwahl/.venv/bin/gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 3
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo useradd --system agwahl && sudo chown -R agwahl /opt/agwahl
sudo systemctl enable --now agwahl
```

Läuft der nginx auf einem anderen Rechner, muss gunicorn statt an `127.0.0.1`
an die Adresse binden, die der nginx erreicht (mit dem Admin abstimmen).

## 4. nginx (Teil für agwahl.oegym.de)

```nginx
location /static/ { alias /opt/agwahl/staticfiles/; }
location /media/  { alias /opt/agwahl/media/; }
location / {
    proxy_pass http://10.25.10.100:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 6m;   # Fotos bis 5 MB
}
```

Die Dateien unter `/static/` und `/media/` müssen auf dem Rechner mit dem nginx
liegen oder von dort erreichbar sein.

## 5. Erster Start

1. `https://agwahl.oegym.de` öffnen, mit einem Lehrkonto anmelden.
2. Dieses Konto zum AG-Admin machen:
   `.venv/bin/python manage.py ag_admin BENUTZERNAME`
3. Unter „Verwaltung“ (`/admin/`) Kategorien und das Schuljahr mit Angebots- und
   Wahlzeitraum anlegen.
4. Einen Schüler anmelden lassen und prüfen: Klasse und Stufe stimmen?

Die Vorführrolle (`--vorfuehrung`) im Betrieb niemandem geben.

## 6. Laufender Betrieb

- **Sicherung:** Datenbank (`db.sqlite3` bzw. PostgreSQL-Dump) und Ordner `media/`
  regelmäßig sichern.
- **Update:** `git pull`, `pip install -r requirements.txt`, `migrate`,
  `collectstatic --noinput`, `sudo systemctl restart agwahl`.
- **Neues Schuljahr:** Nur im Admin anlegen. Klassen aktualisieren sich beim
  nächsten Login aus Keycloak.
- **Fehlersuche:** `journalctl -u agwahl -f`.

## Nie auf den Server oder ins Repo

- `.env` (Secrets), `db.sqlite3`, `media/`
- Ordner `demo/`: erlaubt die Anmeldung ohne Passwort
