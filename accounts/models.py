from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Zusatzdaten zum Benutzer, bei jedem Login aus Keycloak aktualisiert."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    school_class = models.CharField(max_length=20, blank=True)
    # Aus dem Klassennamen abgeleitet; leer, wenn sich keine Stufe bestimmen lässt.
    grade = models.PositiveSmallIntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profil von {self.user}"
