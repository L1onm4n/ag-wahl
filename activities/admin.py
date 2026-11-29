from django.contrib import admin
from django.contrib.auth import get_user_model

from accounts import roles

from .models import Activity, Category, Enrollment, SchoolYear


@admin.register(SchoolYear)
class SchoolYearAdmin(admin.ModelAdmin):
    list_display = ("name", "offer_start", "offer_end", "vote_start", "vote_end")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "position")
    ordering = ("position", "name")


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = (
        "title", "school_year", "category", "leader",
        "weekday", "start_time", "end_time", "max_participants",
    )
    list_filter = ("school_year", "category")
    search_fields = ("title", "description")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Als Leitung kommen nur Lehrkräfte in Frage.
        if db_field.name == "leader":
            teacher_group = roles.DJANGO_GROUP_NAMES[roles.ROLE_TEACHER]
            kwargs["queryset"] = get_user_model().objects.filter(groups__name=teacher_group)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "activity", "status", "class_name")
    list_filter = ("activity__school_year", "status")
    search_fields = ("student__username", "activity__title")
