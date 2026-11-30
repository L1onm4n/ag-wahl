"""Angaben, die jede Seite für Kopfleiste und Navigation braucht."""

from django.conf import settings
from django.shortcuts import resolve_url

from . import permissions


def navigation(request):
    user = getattr(request, "user", None)
    context = {
        "login_url": resolve_url(settings.LOGIN_URL),
        "nav_is_student": False,
        "nav_is_teacher": False,
        "nav_is_admin": False,
        "nav_ignores_periods": False,
    }
    if user is not None and user.is_authenticated:
        context.update(
            nav_is_student=permissions.is_student(user),
            nav_is_teacher=permissions.is_teacher(user),
            nav_is_admin=permissions.is_admin(user),
            nav_ignores_periods=permissions.ignores_periods(user),
        )
    return context
