"""Feste öffentliche Adresse für Anfragen, die über Proxy oder SSH-Tunnel kommen."""

from urllib.parse import urlsplit

from django.conf import settings


class PublicURLMiddleware:
    """Behandelt jede Anfrage so, als käme sie über APP_PUBLIC_URL.

    Keycloak akzeptiert nur die dort eingetragene Rücksprung-Adresse
    (z. B. https://agwahl.oegym.de/oidc/callback/). Kommt die Anfrage aber über
    einen Tunnel als http://localhost:8000 an, würde Django die falsche Adresse
    bilden. Weil der Wert fest aus den Einstellungen kommt, kann ihn auch kein
    manipulierter Host-Header ändern.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        url = urlsplit(settings.APP_PUBLIC_URL) if settings.APP_PUBLIC_URL else None
        self.host = url.netloc if url else None
        self.scheme = url.scheme if url else None

    def __call__(self, request):
        if self.host:
            request.META["HTTP_HOST"] = self.host
            request.META["wsgi.url_scheme"] = self.scheme
            request.META.pop("HTTP_X_FORWARDED_HOST", None)
        return self.get_response(request)
