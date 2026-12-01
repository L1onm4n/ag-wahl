"""Seiten der AG-Wahl. Die Regeln selbst stehen in services.py."""

import csv
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import permissions, rules, services
from .forms import ActivityForm
from .models import Activity, Enrollment, SchoolYear

# --- Hilfen --------------------------------------------------------------


def role_required(*checks):
    """Nur angemeldete Benutzer, auf die eine der Rollenprüfungen zutrifft."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                # Nach einem POST nicht auf die POST-Adresse zurückleiten.
                target = request.get_full_path() if request.method == "GET" else "/"
                return redirect_to_login(target)
            if not any(check(request.user) for check in checks):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


student_required = role_required(permissions.is_student)
teacher_required = role_required(permissions.is_teacher)
staff_required = role_required(permissions.is_teacher, permissions.is_admin)


def current_school_year(today=None):
    """Das zuletzt begonnene Schuljahr, sonst das nächste angelegte."""
    today = today or timezone.localdate()
    return (
        SchoolYear.objects.filter(offer_start__lte=today).order_by("-offer_start").first()
        or SchoolYear.objects.order_by("offer_start").first()
    )


def phase_info(year, today=None):
    """Beschreibt, in welcher Phase sich das Schuljahr befindet (für die Zeitleiste)."""
    if year is None:
        return None
    today = today or timezone.localdate()
    if today < year.offer_start:
        key = "before"
    elif year.is_offer_period(today):
        key = "offer"
    elif today < year.vote_start:
        key = "between"
    elif year.is_vote_period(today):
        key = "vote"
    else:
        key = "done"

    def state(start, end):
        if today > end:
            return "past"
        return "now" if today >= start else "next"

    deadline = {"offer": year.offer_end, "vote": year.vote_end}.get(key)
    return {
        "key": key,
        "year": year,
        "days_left": (deadline - today).days if deadline else None,
        "steps": [
            {"label": "AG-Angebot", "start": year.offer_start, "end": year.offer_end,
             "state": state(year.offer_start, year.offer_end)},
            {"label": "AG-Wahl", "start": year.vote_start, "end": year.vote_end,
             "state": state(year.vote_start, year.vote_end)},
            {"label": "Belegungslisten", "start": None, "end": year.vote_end,
             "state": "now" if key == "done" else "next"},
        ],
    }


def with_counts(queryset):
    """Ergänzt jede AG um die Zahl der zählenden und der entfernten Wahlen."""
    return queryset.annotate(
        active=Count("enrollments", filter=Q(enrollments__status=Enrollment.Status.CHOSEN)),
        removed=Count("enrollments", filter=Q(enrollments__status=Enrollment.Status.REMOVED)),
    ).order_by("category__position", "category__name", "title")


def decorate_capacity(activity):
    """Angaben zur Auslastung für die Anzeige."""
    limit = activity.max_participants
    activity.is_full_now = rules.is_full(activity.active, limit)
    activity.over_by = max(activity.active - limit, 0) if limit else 0
    activity.fill_percent = min(round(activity.active * 100 / limit), 100) if limit else 0
    return activity


# --- Start ----------------------------------------------------------------


def home(request):
    user = request.user
    if user.is_authenticated:
        if permissions.is_student(user):
            return redirect("activities:vote")
        if permissions.is_teacher(user):
            return redirect("activities:my_activities")
        if permissions.is_admin(user):
            return redirect("activities:rosters")
    return render(request, "activities/home.html", {"phase": phase_info(current_school_year())})


# --- Schüler --------------------------------------------------------------


@student_required
def vote(request):
    year = current_school_year()
    profile = getattr(request.user, "profile", None)
    context = {"phase": phase_info(year), "profile": profile, "groups": [], "week": []}
    if year is None or profile is None or profile.grade is None:
        return render(request, "activities/vote.html", context)

    mine = list(
        Enrollment.objects.filter(student=request.user, activity__school_year=year)
        .select_related("activity", "activity__category", "activity__leader")
        .order_by("activity__weekday", "activity__start_time")
    )
    mine_by_activity = {e.activity_id: e for e in mine}
    voting = year.is_vote_period()

    # Vor dem Wahlzeitraum entstehen die Angebote noch; Schüler sehen sie erst ab Wahlbeginn.
    show_offers = timezone.localdate() >= year.vote_start
    activities = (
        list(with_counts(services.available_activities(request.user, year))) if show_offers else []
    )

    groups = []
    for activity in activities:
        decorate_capacity(activity)
        activity.enrollment = mine_by_activity.get(activity.pk)
        activity.clash = None
        if activity.enrollment is None:
            activity.clash = next(
                (e.activity for e in mine if activity.overlaps(e.activity)), None
            )
        if not groups or groups[-1]["category"] != activity.category:
            groups.append({"category": activity.category, "activities": []})
        groups[-1]["activities"].append(activity)

    week = [
        {"label": label, "entries": [e for e in mine if e.activity.weekday == value]}
        for value, label in Activity.Weekday.choices
    ]
    context.update(
        groups=groups,
        week=week,
        mine=mine,
        voting=voting,
        show_offers=show_offers,
        weekdays=Activity.Weekday.choices,
    )
    return render(request, "activities/vote.html", context)


def _back_to_vote(activity_pk):
    return redirect(f"{reverse('activities:vote')}#ag-{activity_pk}")


@require_POST
@student_required
def vote_choose(request, pk):
    activity = get_object_or_404(Activity.objects.select_related("school_year"), pk=pk)
    try:
        result = services.choose(request.user, activity)
    except services.RuleViolation as error:
        messages.error(request, str(error))
    else:
        if result.was_full:
            messages.warning(
                request,
                f"„{activity.title}“ ist gespeichert. Die AG ist aber schon voll, "
                "deshalb bekommen Sie eventuell keinen Platz.",
            )
        else:
            messages.success(request, f"Sie haben „{activity.title}“ gewählt.")
    return _back_to_vote(pk)


@require_POST
@student_required
def vote_withdraw(request, pk):
    activity = get_object_or_404(Activity.objects.select_related("school_year"), pk=pk)
    try:
        services.withdraw(request.user, activity)
    except services.RuleViolation as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Ihre Wahl für „{activity.title}“ ist zurückgezogen.")
    return _back_to_vote(pk)


# --- Lehrkräfte: Angebot --------------------------------------------------


@teacher_required
def my_activities(request):
    year = current_school_year()
    activities = []
    if year:
        activities = [
            decorate_capacity(a)
            for a in with_counts(
                Activity.objects.filter(school_year=year, leader=request.user)
            ).select_related("category")
        ]
    return render(request, "activities/my_activities.html", {
        "phase": phase_info(year),
        "activities": activities,
        "can_offer": bool(year and (year.is_offer_period() or permissions.ignores_periods(request.user))),
        "counts_visible": bool(
            year and (timezone.localdate() >= year.vote_start or permissions.ignores_periods(request.user))
        ),
        "vote_over": bool(year and year.is_vote_over()),
    })


def _activity_form(request, activity):
    """Gemeinsamer Ablauf für Anlegen und Bearbeiten."""
    is_new = activity.pk is None
    old_photo = activity.photo.name if activity.photo else ""
    form = ActivityForm(request.POST or None, request.FILES or None, instance=activity)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        try:
            services.save_activity(obj, request.user)
        except services.RuleViolation as error:
            messages.error(request, str(error))
        else:
            # Ersetztes oder entferntes Foto nicht als verwaiste Datei liegen lassen.
            if old_photo and old_photo != (obj.photo.name if obj.photo else ""):
                obj.photo.storage.delete(old_photo)
            verb = "angelegt" if is_new else "gespeichert"
            messages.success(request, f"„{obj.title}“ wurde {verb}.")
            return redirect("activities:my_activities")
    return render(request, "activities/activity_form.html", {
        "form": form, "is_new": is_new, "year": activity.school_year, "activity": activity,
    })


def _offer_guard(request, year):
    try:
        services.check_offer_allowed(request.user, year)
    except services.RuleViolation as error:
        messages.error(request, str(error))
        return redirect("activities:my_activities")
    return None


@teacher_required
def activity_create(request):
    year = current_school_year()
    blocked = _offer_guard(request, year)
    if blocked:
        return blocked
    return _activity_form(request, Activity(school_year=year, leader=request.user))


@teacher_required
def activity_edit(request, pk):
    activity = get_object_or_404(Activity, pk=pk, leader=request.user)
    blocked = _offer_guard(request, activity.school_year)
    if blocked:
        return blocked
    return _activity_form(request, activity)


@teacher_required
def activity_delete(request, pk):
    activity = get_object_or_404(Activity, pk=pk, leader=request.user)
    blocked = _offer_guard(request, activity.school_year)
    if blocked:
        return blocked
    if request.method == "POST":
        title = activity.title
        try:
            services.delete_activity(activity, request.user)
        except services.RuleViolation as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"„{title}“ wurde gelöscht.")
        return redirect("activities:my_activities")
    return render(request, "activities/activity_delete.html", {"activity": activity})


# --- Belegungslisten ------------------------------------------------------


def _visible_activities(user):
    """Administratoren sehen alle AGs, Lehrkräfte nur die eigenen."""
    queryset = Activity.objects.select_related("category", "leader", "school_year")
    if not permissions.is_admin(user):
        queryset = queryset.filter(leader=user)
    return queryset


def _selected_year(request):
    """Das über ?jahr= gewählte Schuljahr (Archiv), sonst das aktuelle."""
    raw = request.GET.get("jahr", "")
    if raw.isascii() and raw.isdigit() and len(raw) < 10:
        return get_object_or_404(SchoolYear, pk=int(raw))
    return current_school_year()


def _roster_activities(user, year):
    """AGs samt Wahlen, nach Klasse und Name sortiert."""
    enrollments = Enrollment.objects.select_related("student").order_by(
        "class_name", "student__last_name", "student__first_name", "student__username"
    )
    queryset = with_counts(_visible_activities(user).filter(school_year=year)).prefetch_related(
        Prefetch("enrollments", queryset=enrollments, to_attr="roster")
    )
    activities = [decorate_capacity(a) for a in queryset]
    for activity in activities:
        # Natürliche Reihenfolge der Klassen: 5a vor 10a (Sortierung bleibt sonst stabil).
        activity.roster.sort(key=lambda e: _class_key(e.class_name))
    return activities


def _rosters_open(user, year):
    """Belegungslisten gibt es nach der Wahl, für die Vorführrolle jederzeit."""
    return bool(year and (year.is_vote_over() or permissions.ignores_periods(user)))


def _class_key(class_name):
    digits = ""
    for char in class_name:
        if not char.isdigit():
            break
        digits += char
    return (int(digits) if digits else 99, class_name.lower())


@staff_required
def rosters(request):
    year = _selected_year(request)
    ready = _rosters_open(request.user, year)
    activities = []
    if ready:
        activities = [
            decorate_capacity(a)
            for a in with_counts(_visible_activities(request.user).filter(school_year=year))
        ]
    return render(request, "activities/rosters.html", {
        "year": year,
        "years": SchoolYear.objects.all(),
        "ready": ready,
        "activities": activities,
        "over_count": sum(1 for a in activities if a.over_by),
        "phase": phase_info(year),
    })


@staff_required
def rosters_print(request):
    year = _selected_year(request)
    if not _rosters_open(request.user, year):
        return redirect("activities:rosters")
    return render(request, "activities/rosters_print.html", {
        "year": year, "activities": _roster_activities(request.user, year),
    })


def _csv_safe(value):
    """Verhindert, dass Tabellenprogramme Zellinhalte als Formel ausführen."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@staff_required
def rosters_csv(request):
    year = _selected_year(request)
    if not _rosters_open(request.user, year):
        return redirect("activities:rosters")
    activities = _roster_activities(request.user, year)
    only = request.GET.get("ag", "")
    if only:
        activities = [a for a in activities if str(a.pk) == only]

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="belegungsliste.csv"'
    response.write("﻿")  # BOM, damit Excel die Umlaute richtig liest
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["AG", "Kategorie", "Leitung", "Nachname", "Vorname", "Benutzername",
                     "Klasse", "Status"])
    for activity in activities:
        leader = activity.leader.get_full_name() or activity.leader.username
        for entry in activity.roster:
            row = [activity.title, activity.category.name, leader,
                   entry.student.last_name, entry.student.first_name, entry.student.username,
                   entry.class_name, entry.get_status_display()]
            writer.writerow([_csv_safe(v) for v in row])
    return response


@staff_required
def roster_detail(request, pk):
    activity = get_object_or_404(_visible_activities(request.user), pk=pk)
    if not _rosters_open(request.user, activity.school_year):
        messages.info(request, "Die Belegungsliste ist erst nach dem Ende der Wahl verfügbar.")
        return redirect("activities:rosters")
    activity = next(
        a for a in _roster_activities(request.user, activity.school_year) if a.pk == activity.pk
    )
    return render(request, "activities/roster_detail.html", {"activity": activity})


def _change_enrollment(request, pk, action, success_text):
    enrollment = get_object_or_404(
        Enrollment.objects.select_related("activity__school_year", "student"),
        pk=pk,
        activity__in=_visible_activities(request.user),
    )
    try:
        action(enrollment, request.user)
    except services.RuleViolation as error:
        messages.error(request, str(error))
    else:
        name = enrollment.student.get_full_name() or enrollment.student.username
        messages.success(request, success_text.format(name=name))
    url = reverse("activities:roster_detail", args=[enrollment.activity_id])
    return redirect(f"{url}#wahl-{enrollment.pk}")


@require_POST
@staff_required
def enrollment_remove(request, pk):
    return _change_enrollment(
        request, pk, services.remove,
        "{name} wurde aus der AG entfernt. Sie können das rückgängig machen.",
    )


@require_POST
@staff_required
def enrollment_restore(request, pk):
    return _change_enrollment(request, pk, services.restore, "{name} ist wieder in der AG.")
