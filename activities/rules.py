"""Reine Regeln der AG-Wahl, ohne Django-Abhängigkeit (daher einfach testbar)."""


def times_overlap(weekday_a, start_a, end_a, weekday_b, start_b, end_b):
    """Überschneiden sich zwei wöchentliche Termine?

    Gleicher Wochentag und überlappende Zeiträume. Direktes Aneinandergrenzen
    (Ende 15:50, Beginn 15:50) zählt nicht als Überschneidung.
    """
    return weekday_a == weekday_b and start_a < end_b and start_b < end_a


def grade_in_range(grade, grade_from, grade_to):
    """Liegt die Jahrgangsstufe im Bereich der AG? None passt nirgends."""
    if grade is None:
        return False
    return grade_from <= grade <= grade_to


def is_full(active_count, max_participants):
    """Ist die AG voll oder überfüllt? Ohne Höchstzahl ist sie nie voll."""
    return max_participants is not None and active_count >= max_participants


def period_errors(offer_start, offer_end, vote_start, vote_end):
    """Prüft die Zeiträume eines Schuljahrs und gibt Fehlermeldungen zurück.

    Alle Grenzen sind Daten ohne Uhrzeit und gelten einschließlich.
    Angebots- und Wahlzeitraum dürfen sich nicht überlappen.
    """
    errors = []
    if offer_start > offer_end:
        errors.append("Das Ende des Angebotszeitraums liegt vor seinem Beginn.")
    if vote_start > vote_end:
        errors.append("Das Ende des Wahlzeitraums liegt vor seinem Beginn.")
    if offer_end >= vote_start:
        errors.append(
            "Angebots- und Wahlzeitraum dürfen sich nicht überlappen: "
            "Der Angebotszeitraum muss vor dem Wahlzeitraum enden."
        )
    return errors
