# AG-Wahl: Einrichtung

Anmeldung über den Keycloak der Schule (OpenID Connect): `https://sso.oegym.de`,
Realm `ucs`, Client `agwahl`.

Für den Betrieb in der Schule: siehe [BETRIEB.md](BETRIEB.md).

## Voraussetzungen

- Python 3 mit `venv`
- Client-Secret vom Keycloak-Admin
- Im Keycloak-Client `agwahl` eingetragene Rücksprung-Adresse der App
  (`https://agwahl.oegym.de/*`; für lokales Testen zusätzlich `http://localhost:8000/*`)

## Einrichtung (Windows, PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env   # danach .env ausfüllen
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

`settings.py` liest `.env` beim Start selbst ein. Die Datei nie committen.

## Wo läuft die App?

| `APP_PUBLIC_URL` in `.env` | Aufruf im Browser | Im Keycloak-Client nötig |
|---|---|---|
| leer | `http://localhost:8000` | `http://localhost:8000/*` |
| `https://agwahl.oegym.de` | `https://agwahl.oegym.de` | `https://agwahl.oegym.de/*` (ist eingetragen) |

Im zweiten Fall leitet der Webserver der Schule an Port 8000 weiter. Läuft Django
auf dem eigenen Rechner, kann ein SSH-Tunnel den Port zum Server bringen
(Benutzer und Ziel-Port beim Admin erfragen):

```powershell
ssh -N -R 8000:127.0.0.1:8000 BENUTZER@10.25.10.100
```

## Rollen

Aus der Userinfo von Keycloak (`accounts/roles.py`):

- Schüler: `ucsschoolRole` `student:school:OEG` oder Gruppe `schueler-oeg`
- Lehrkraft: `ucsschoolRole` `teacher:school:OEG` oder Gruppe `lehrer-oeg`
- Klasse: Gruppe `OEG-5a` ergibt Klasse `5a`, Jahrgangsstufe 5
- AG-Administrator: Lehrkraft, einmal angemeldet, dann
  `python manage.py ag_admin BENUTZERNAME` (Zugang zu `/admin/`)

## Seiten

| Adresse | Für wen | Inhalt |
|---|---|---|
| `/wahl/` | Schüler | AGs nach Kategorien wählen, Wochenplan |
| `/meine-ags/` | Lehrkräfte | AGs anbieten (nur im Angebotszeitraum) |
| `/listen/` | Lehrkräfte, Administratoren | Belegungslisten nach Wahlende, Entfernen und Rückgängig, Druck und CSV |
| `/admin/` | Administratoren mit `is_staff` | Schuljahre und Kategorien |


## Testen

```powershell
.\.venv\Scripts\python manage.py test activities
.\.venv\Scripts\python -m unittest discover -s accounts/tests -t .
```

Oberstufen-Gruppen ohne Zahl (z. B. `OEG-Q1`) werden noch nicht als Klasse erkannt.
