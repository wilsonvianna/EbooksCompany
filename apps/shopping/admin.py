from django.contrib import admin

from .models import CartItem, Favorite, Order, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ("title", "slug", "unit_price", "ebook")
    readonly_fields = ("title", "slug", "unit_price", "ebook")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    fields = ("gateway_payment_id", "status", "status_detail", "amount", "currency")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False



@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("public_id", "user", "status", "total", "currency", "created_at", "paid_at")
    list_filter = ("status", "currency", "created_at")
    search_fields = ("public_id", "user__username", "user__email")
    readonly_fields = (
        "public_id",
        "user",
        "status",
        "total",
        "currency",
        "preference_id",
        "created_at",
        "paid_at",
    )
    inlines = (OrderItemInline, PaymentInline)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user", "ebook", "added_at")
    search_fields = ("user__username", "user__email", "ebook__title")
    readonly_fields = ("user", "ebook", "added_at")

    def has_add_permission(self, request):
        return False


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "ebook", "added_at")
    search_fields = ("user__username", "user__email", "ebook__title")
    readonly_fields = ("user", "ebook", "added_at")

    def has_add_permission(self, request):
        return False
