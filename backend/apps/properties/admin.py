from django.contrib import admin

from apps.properties.models import Property, PropertyOwnership, PropertyRepresentation


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("address", "city", "district", "rooms", "total_area", "floor", "total_floors")
    list_filter = ("city", "district", "rooms", "condition")
    search_fields = ("address", "district")


@admin.register(PropertyOwnership)
class PropertyOwnershipAdmin(admin.ModelAdmin):
    list_display = ("property", "owner", "share", "status", "reviewed_at")
    list_filter = ("status",)
    readonly_fields = ("property", "owner", "evidence", "reviewed_by", "reviewed_at")


@admin.register(PropertyRepresentation)
class PropertyRepresentationAdmin(admin.ModelAdmin):
    list_display = ("property", "representative", "status", "reviewed_at")
    list_filter = ("status",)
    readonly_fields = ("property", "representative", "mandate_document", "reviewed_by", "reviewed_at")
