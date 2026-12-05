from django.contrib import admin

from .models import MentorAssignment, MentorProfile


@admin.register(MentorProfile)
class MentorProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "created_at"]
    search_fields = ["user__email"]


@admin.register(MentorAssignment)
class MentorAssignmentAdmin(admin.ModelAdmin):
    list_display = ["user", "mentor", "started_at", "ended_at", "is_active"]
    list_filter = ["ended_at"]
    search_fields = ["user__email", "mentor__email"]
    readonly_fields = ["created_at", "updated_at"]
