"""Abmelden auch bei Keycloak (RP-initiated Logout)."""

from urllib.parse import urlencode

from django.conf import settings


def provider_logout(request):
    """Baut die Logout-URL von Keycloak.

    Wird von mozilla-django-oidc aufgerufen, solange die Sitzung noch den
    ID-Token enthält (OIDC_STORE_ID_TOKEN = True). Die Rücksprung-Adresse muss
    im Keycloak-Client unter "Valid post logout redirect URIs" stehen.
    """
    params = {
        "post_logout_redirect_uri": settings.OIDC_LOGOUT_REDIRECT_URL,
        "client_id": settings.OIDC_RP_CLIENT_ID,
    }
    id_token = request.session.get("oidc_id_token")
    if id_token:
        params["id_token_hint"] = id_token
    return f"{settings.OIDC_OP_LOGOUT_ENDPOINT}?{urlencode(params)}"
