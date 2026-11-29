"""Rollen- und Klassenlogik aus den OIDC-Claims.

Dieses Modul hat bewusst keine Django-Abhängigkeiten, damit es ohne
Projektumgebung getestet werden kann.

Annahmen (mit dem UCS-Admin abgestimmt):
- Der Claim "groups" enthält die Namen aller Gruppen des Benutzers.
- Schüler gehören zur Gruppe "oeg-schueler", Lehrkräfte zu "oeg-lehrer".
- Klassen sind ebenfalls Gruppen. Deren Namensschema ist noch offen und
  steht deshalb in CLASS_GROUP_PATTERN (bei Bedarf anpassen).
"""

import re

ROLE_STUDENT = "schueler"
ROLE_TEACHER = "lehrer"

# Keycloak-Gruppenname -> interne Rolle
ROLE_GROUPS = {
    "oeg-schueler": ROLE_STUDENT,
    "oeg-lehrer": ROLE_TEACHER,
}

# Interne Rolle -> Name der zugehörigen Django-Gruppe
DJANGO_GROUP_NAMES = {
    ROLE_STUDENT: "schueler",
    ROLE_TEACHER: "lehrer",
}

# Zusatzrolle: Administratoren sind Lehrer, die in Django zusätzlich in dieser
# Gruppe stehen. Sie wird nur in Django gepflegt, nie aus Keycloak übernommen.
ADMIN_GROUP_NAME = "ag-admin"

# Platzhalter: Klassen wie "5a", "10b". Anpassen, sobald das echte Schema bekannt ist.
CLASS_GROUP_PATTERN = re.compile(r"^\d{1,2}[a-z]$", re.IGNORECASE)

_GRADE_PATTERN = re.compile(r"^(\d{1,2})")


def extract_groups(claims, claim_name="groups"):
    """Gibt die Gruppennamen aus den Claims als Menge zurück.

    Toleriert, dass Keycloak Gruppen mit Pfad liefert ("/5a"): es wird nur
    das letzte Pfadsegment verwendet.
    """
    raw = claims.get(claim_name) or []
    if isinstance(raw, str):
        raw = [raw]
    groups = set()
    for entry in raw:
        name = str(entry).strip().rstrip("/").split("/")[-1]
        if name:
            groups.add(name)
    return groups


def role_from_groups(groups):
    """Leitet die Rolle aus den Gruppen ab.

    Gehört jemand zu beiden Rollengruppen, hat die Lehrkraft Vorrang.
    Ohne Rollengruppe wird None zurückgegeben (Login soll dann abgelehnt werden).
    """
    roles = {ROLE_GROUPS[g] for g in groups if g in ROLE_GROUPS}
    if ROLE_TEACHER in roles:
        return ROLE_TEACHER
    if ROLE_STUDENT in roles:
        return ROLE_STUDENT
    return None


def school_classes_from_groups(groups, pattern=CLASS_GROUP_PATTERN):
    """Gibt alle Gruppen zurück, die dem Klassenschema entsprechen (sortiert)."""
    return sorted(g for g in groups if pattern.match(g))


def grade_from_class(school_class):
    """Jahrgangsstufe aus dem Klassennamen ("5a" -> 5, "10b" -> 10).

    Gibt None zurück, wenn sich keine Stufe zwischen 1 und 13 ableiten lässt
    (z. B. bei leerem Namen oder unbekanntem Schema in der Oberstufe).
    """
    if not school_class:
        return None
    match = _GRADE_PATTERN.match(school_class.strip())
    if not match:
        return None
    grade = int(match.group(1))
    return grade if 1 <= grade <= 13 else None
