from django.urls import path

from . import views

app_name = "activities"

urlpatterns = [
    path("", views.home, name="home"),
    # Schüler
    path("wahl/", views.vote, name="vote"),
    path("wahl/<int:pk>/waehlen/", views.vote_choose, name="vote_choose"),
    path("wahl/<int:pk>/zurueckziehen/", views.vote_withdraw, name="vote_withdraw"),
    # Lehrkräfte: Angebot
    path("meine-ags/", views.my_activities, name="my_activities"),
    path("meine-ags/neu/", views.activity_create, name="activity_create"),
    path("meine-ags/<int:pk>/bearbeiten/", views.activity_edit, name="activity_edit"),
    path("meine-ags/<int:pk>/loeschen/", views.activity_delete, name="activity_delete"),
    # Belegungslisten
    path("listen/", views.rosters, name="rosters"),
    path("listen/druck/", views.rosters_print, name="rosters_print"),
    path("listen/export.csv", views.rosters_csv, name="rosters_csv"),
    path("listen/<int:pk>/", views.roster_detail, name="roster_detail"),
    path("listen/wahl/<int:pk>/entfernen/", views.enrollment_remove, name="enrollment_remove"),
    path("listen/wahl/<int:pk>/wiederherstellen/", views.enrollment_restore, name="enrollment_restore"),
]
