from django.contrib import admin

from .models import Goal


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ["user", "title", "status", "current_level", "created_at"]
    list_filter = ["status", "current_level", "preferred_language"]
    search_fields = ["user__email", "title"]
    readonly_fields = ["created_at", "updated_at"]
