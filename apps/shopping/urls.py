from django.urls import path

from . import views

app_name = "shopping"

urlpatterns = [
    path("cart/", views.cart, name="cart"),
    path("cart/add/<slug:slug>/", views.add_to_cart, name="add_to_cart"),
    path("cart/remove/<int:item_id>/", views.remove_from_cart, name="remove_from_cart"),
    path("checkout/", views.checkout, name="checkout"),
    path("favorites/", views.favorites, name="favorites"),
    path("favorites/add/<slug:slug>/", views.add_to_favorites, name="add_to_favorites"),
    path(
        "favorites/remove/<int:favorite_id>/",
        views.remove_from_favorites,
        name="remove_from_favorites",
    ),
    path("orders/", views.order_history, name="order_history"),
    path("orders/<uuid:public_id>/", views.order_result, name="order_result"),
    path("library/", views.digital_library, name="library"),
    path("library/download/<int:item_id>/", views.download_ebook, name="download_ebook"),
    path("mercado-pago/webhook/", views.mercado_pago_webhook, name="mercado_pago_webhook"),
]
