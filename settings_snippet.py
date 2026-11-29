"""Ergänzungen für settings.py und urls.py (Django + mozilla-django-oidc).

Installation:   pip install mozilla-django-oidc
Secrets nie ins Repository: Client-Secret kommt aus der Umgebung.
"""

import os

# --- settings.py ------------------------------------------------------------

INSTALLED_APPS += [
    "mozilla_django_oidc",
    "accounts",
]

AUTHENTICATION_BACKENDS = [
    "accounts.backends.KeycloakBackend",
    # Kein ModelBackend: Anmeldung nur über Keycloak. Für den Django-Admin
    # lokal bei Bedarf "django.contrib.auth.backends.ModelBackend" ergänzen.
]

KEYCLOAK_BASE_URL = os.environ.get("KEYCLOAK_BASE_URL", "http://localhost:8080")
KEYCLOAK_REALM = os.environ.get("KEYCLOAK_REALM", "ucs")
_OIDC = f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect"

OIDC_RP_CLIENT_ID = os.environ.get("OIDC_CLIENT_ID", "ag-wahl-dev")
OIDC_RP_CLIENT_SECRET = os.environ["OIDC_CLIENT_SECRET"]
OIDC_RP_SIGN_ALGO = "RS256"
OIDC_RP_SCOPES = "openid profile email"
OIDC_USE_PKCE = True  # der Client verlangt PKCE (S256)

OIDC_OP_AUTHORIZATION_ENDPOINT = f"{_OIDC}/auth"
OIDC_OP_TOKEN_ENDPOINT = f"{_OIDC}/token"
OIDC_OP_USER_ENDPOINT = f"{_OIDC}/userinfo"
OIDC_OP_JWKS_ENDPOINT = f"{_OIDC}/certs"

# Abmelden auch bei Keycloak
OIDC_STORE_ID_TOKEN = True
OIDC_OP_LOGOUT_ENDPOINT = f"{_OIDC}/logout"
OIDC_OP_LOGOUT_URL_METHOD = "accounts.oidc.provider_logout"
OIDC_LOGOUT_REDIRECT_URL = os.environ.get("OIDC_LOGOUT_REDIRECT_URL", "http://localhost:8000/")

LOGIN_URL = "oidc_authentication_init"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# --- urls.py ----------------------------------------------------------------
#
#   from django.urls import include, path
#   urlpatterns += [path("oidc/", include("mozilla_django_oidc.urls"))]
#
# Das ergibt die Callback-Adresse /oidc/callback/ (im Keycloak-Client eingetragen).
# Logout in Templates per POST-Formular an "oidc_logout" (CSRF-Token nicht vergessen).
