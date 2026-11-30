"""Rollen- und Klassenlogik aus den OIDC-Claims von sso.oegym.de (UCS@school).

Dieses Modul hat bewusst keine Django-Abhängigkeiten, damit es ohne
Projektumgebung getestet werden kann.

So sehen die Claims aus (Userinfo-Endpoint):
- "ucsschoolRole": ["student:school:OEG"] bzw. ["teacher:school:OEG"]
- "groups": ["Domain Users OEG", "OEG-5a", "schueler-oeg"]
  Rollengruppen heißen "schueler-oeg" und "lehrer-oeg", Klassen "OEG-<Klasse>".
"""

import re

SCHOOL = "OEG"

ROLE_STUDENT = "schueler"
ROLE_TEACHER = "lehrer"

# UCS@school-Rolle (vor ":school:") -> interne Rolle
UCS_ROLES = {
    "student": ROLE_STUDENT,
    "teacher": ROLE_TEACHER,
}

# Keycloak-Gruppenname (klein geschrieben) -> interne Rolle
ROLE_GROUPS = {
    f"schueler-{SCHOOL.lower()}": ROLE_STUDENT,
    f"lehrer-{SCHOOL.lower()}": ROLE_TEACHER,
    # Namen im Test-Keycloak (über den SSH-Tunnel auf localhost:8080)
    f"{SCHOOL.lower()}-schueler": ROLE_STUDENT,
    f"{SCHOOL.lower()}-lehrer": ROLE_TEACHER,
}

# Interne Rolle -> Name der zugehörigen Django-Gruppe
DJANGO_GROUP_NAMES = {
    ROLE_STUDENT: "schueler",
    ROLE_TEACHER: "lehrer",
}

# Zusatzrolle: Administratoren sind Lehrer, die in Django zusätzlich in dieser
# Gruppe stehen. Sie wird nur in Django gepflegt, nie aus Keycloak übernommen.
ADMIN_GROUP_NAME = "ag-admin"

# Zusatzrolle zum Vorführen: Für Mitglieder gelten die Zeiträume nicht (AGs
# jederzeit anbieten, Belegungslisten jederzeit). Ebenfalls nur in Django gepflegt.
PRESENTER_GROUP_NAME = "ag-vorfuehrung"

# Klassengruppen wie "OEG-5a" oder "OEG-10b". Arbeitsgruppen heißen in UCS@school
# ebenfalls "OEG-<Name>", deshalb nur Namen, die mit der Stufe beginnen.
# Der Test-Keycloak nennt Klassen ohne Schulkürzel ("5a").
# Oberstufen-Kurse ohne Zahl (z. B. "OEG-Q1") erkennt das noch nicht.
CLASS_GROUP_PATTERN = re.compile(rf"^(?:{SCHOOL}-)?(\d{{1,2}}[a-z]{{0,3}})$", re.IGNORECASE)

_GRADE_PATTERN = re.compile(r"^(\d{1,2})")


def extract_groups(claims, claim_name="groups"):
    """Gibt die Gruppennamen aus den Claims als Menge zurück.

    Toleriert, dass Keycloak Gruppen mit Pfad liefert ("/OEG-5a"): es wird nur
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


def _ucs_roles(claims):
    raw = claims.get("ucsschoolRole") or []
    if isinstance(raw, str):
        raw = [raw]
    found = set()
    for entry in raw:
        parts = str(entry).split(":")
        # Form "<rolle>:school:<schule>"; nur Rollen an dieser Schule zählen.
        if len(parts) == 3 and parts[1] == "school" and parts[2].upper() == SCHOOL:
            role = UCS_ROLES.get(parts[0].lower())
            if role:
                found.add(role)
    return found


def role_from_claims(claims):
    """Leitet die Rolle aus "ucsschoolRole" und den Gruppen ab.

    Gehört jemand zu beiden Rollen, hat die Lehrkraft Vorrang. Ohne erkannte
    Rolle wird None zurückgegeben (der Login wird dann abgelehnt).
    """
    found = _ucs_roles(claims)
    found |= {ROLE_GROUPS[g.lower()] for g in extract_groups(claims) if g.lower() in ROLE_GROUPS}
    if ROLE_TEACHER in found:
        return ROLE_TEACHER
    if ROLE_STUDENT in found:
        return ROLE_STUDENT
    return None


def school_classes_from_groups(groups, pattern=CLASS_GROUP_PATTERN):
    """Gibt die Klassen aus den Gruppen zurück, ohne Schulkürzel ("OEG-5a" -> "5a")."""
    classes = []
    for group in groups:
        match = pattern.match(group)
        if match:
            classes.append(match.group(1))
    return sorted(classes)


def grade_from_class(school_class):
    """Jahrgangsstufe aus dem Klassennamen ("5a" -> 5, "10b" -> 10).

    Gibt None zurück, wenn sich keine Stufe zwischen 1 und 13 ableiten lässt.
    """
    if not school_class:
        return None
    match = _GRADE_PATTERN.match(school_class.strip())
    if not match:
        return None
    grade = int(match.group(1))
    return grade if 1 <= grade <= 13 else None
