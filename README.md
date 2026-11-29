# AG-Wahl: Einrichtung der Entwicklungsumgebung

Anmeldung über Keycloak (OpenID Connect, Realm `ucs`, Client `ag-wahl-dev`).

## Voraussetzungen

- Python 3 mit `venv`
- SSH-Tunnel zum Test-Keycloak läuft, sodass `http://localhost:8080` erreichbar ist
- Django läuft lokal auf Port 8000 (passt zur Redirect-URI `http://localhost:8000/oidc/callback/`)

## Einrichtung

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Django-Grundgerüst erzeugen (manage.py und Paket "config")
django-admin startproject config .
```

Danach:

1. `settings_snippet.py` lesen und die Einstellungen in `config/settings.py` übernehmen
   (`INSTALLED_APPS`, `AUTHENTICATION_BACKENDS`, `OIDC_*`, `LOGIN_URL`).
2. In `config/urls.py` ergänzen:
   `path("oidc/", include("mozilla_django_oidc.urls"))`
3. `.env.example` nach `.env` kopieren und das Client-Secret eintragen
   (Keycloak-Admin-Konsole: Clients, `ag-wahl-dev`, Credentials).
4. Umgebung laden, Datenbank anlegen, starten:

```bash
set -a; source .env; set +a
python manage.py makemigrations accounts
python manage.py migrate
python manage.py runserver 8000
```

## Seiten

| Adresse | Für wen | Inhalt |
|---|---|---|
| `/wahl/` | Schüler | AGs nach Kategorien wählen, Wochenplan |
| `/meine-ags/` | Lehrkräfte | AGs anbieten (nur im Angebotszeitraum) |
| `/listen/` | Lehrkräfte, Administratoren | Belegungslisten nach Wahlende, Entfernen und Rückgängig, Druck und CSV |
| `/admin/` | Administratoren mit `is_staff` | Schuljahre und Kategorien |

Alle Django-Tests: `python manage.py test activities`

## Testen

Rollenlogik (ohne Django lauffähig):

```bash
python3 -m unittest discover -s accounts/tests -t .
```

Login: `http://localhost:8000/oidc/authenticate/` aufrufen und sich mit `test.schueler`
oder `test.lehrer` anmelden. Danach sollte der Benutzer mit Django-Gruppe
(`schueler` oder `lehrer`) und Klasse im Profil angelegt sein.

## Hinweise

- Die Klassengruppen (`5a`, `5b`, `6a`) sind Platzhalter. Das echte Namensschema
  gehört in `CLASS_GROUP_PATTERN` in `accounts/roles.py`.
- Das Client-Secret nie committen.
