from django.contrib import admin
from .models import Ebook


@admin.register(Ebook)
class EbookAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "price",
        "is_active",
        "digital_file",
        "updated_at",
    )
    list_filter = ("category", "is_active")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    list_editable = ("is_active",)
