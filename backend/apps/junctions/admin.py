from django.contrib import admin
from .models import Junction, JunctionState


class JunctionStateInline(admin.StackedInline):
    model = JunctionState
    extra = 0


@admin.register(Junction)
class JunctionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")
    inlines = [JunctionStateInline]