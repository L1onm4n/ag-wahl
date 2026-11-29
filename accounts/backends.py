"""Authentifizierungs-Backend für die Anmeldung über Keycloak (OIDC).

Wichtig: mozilla-django-oidc liest die Claims vom Userinfo-Endpoint, nicht
aus dem ID-Token. Der Mapper "groups" im Keycloak-Client muss deshalb
"Add to userinfo" aktiviert haben (ist in ag-wahl-dev so eingestellt).
"""

from django.contrib.auth.models import Group
from mozilla_django_oidc.auth import OIDCAuthenticationBackend

from . import roles
from .models import Profile

# Interne Rolle -> Name der Django-Gruppe (die Zusatzgruppe für Administratoren
# fehlt hier bewusst: sie wird nur in Django gepflegt und hier nie angefasst)
DJANGO_GROUPS = roles.DJANGO_GROUP_NAMES


class KeycloakBackend(OIDCAuthenticationBackend):
    def verify_claims(self, claims):
        """Nur Benutzer mit Benutzername und einer bekannten Rollengruppe dürfen rein."""
        if not claims.get("preferred_username"):
            return False
        groups = roles.extract_groups(claims)
        return roles.role_from_groups(groups) is not None

    def filter_users_by_claims(self, claims):
        """Zuordnung über den Benutzernamen (statt über die E-Mail-Adresse)."""
        username = claims.get("preferred_username")
        if not username:
            return self.UserModel.objects.none()
        return self.UserModel.objects.filter(username__iexact=username)

    def create_user(self, claims):
        # Ohne Passwort angelegt: Django markiert es als unbenutzbar.
        user = self.UserModel.objects.create_user(
            username=claims["preferred_username"],
            email=claims.get("email", ""),
        )
        return self.update_user(user, claims)

    def update_user(self, user, claims):
        user.first_name = claims.get("given_name", "")
        user.last_name = claims.get("family_name", "")
        user.email = claims.get("email", user.email)
        user.save()

        groups = roles.extract_groups(claims)
        self._sync_role(user, roles.role_from_groups(groups))

        classes = roles.school_classes_from_groups(groups)
        profile, _ = Profile.objects.get_or_create(user=user)
        profile.school_class = classes[0] if classes else ""
        profile.grade = roles.grade_from_class(profile.school_class)
        profile.save()
        return user

    @staticmethod
    def _sync_role(user, role):
        """Setzt genau die zur Rolle passende Django-Gruppe, entfernt die andere."""
        wanted = DJANGO_GROUPS.get(role)
        for name in DJANGO_GROUPS.values():
            group, _ = Group.objects.get_or_create(name=name)
            if name == wanted:
                user.groups.add(group)
            else:
                user.groups.remove(group)
