import json
import logging
from pathlib import PurePosixPath
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.Product.models import Ebook
from .models import CartItem, Favorite, Order, OrderItem
from .payments import (
    MercadoPagoClient,
    MercadoPagoError,
    record_verified_payment,
    verify_webhook_signature,
)

logger = logging.getLogger(__name__)


def _safe_return_url(request, fallback):
    return_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(
        return_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return return_url
    return fallback


@login_required
def cart(request):
    items = CartItem.objects.filter(
        user=request.user,
        ebook__is_active=True,
    ).select_related("ebook")
    total = sum((item.ebook.price for item in items), Decimal("0.00"))
    missing_files = [item.ebook.title for item in items if not item.ebook.digital_file]
    return render(
        request,
        "shopping/cart.html",
        {
            "cart_items": items,
            "cart_total": total,
            "checkout_ready": bool(items) and not missing_files,
            "missing_files": missing_files,
        },
    )


@login_required
def favorites(request):
    favorite_items = Favorite.objects.filter(
        user=request.user,
        ebook__is_active=True,
    ).select_related("ebook")
    return render(
        request,
        "shopping/favorites.html",
        {"favorite_items": favorite_items},
    )


@login_required
@require_POST
def add_to_cart(request, slug):
    ebook = get_object_or_404(Ebook, slug=slug, is_active=True)
    _, created = CartItem.objects.get_or_create(user=request.user, ebook=ebook)
    if created:
        messages.success(request, f'"{ebook.title}" foi adicionado ao carrinho.')
    else:
        messages.info(request, "Este ebook já está no seu carrinho.")
    return redirect(_safe_return_url(request, reverse("shopping:cart")))


@login_required
@require_POST
def remove_from_cart(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id, user=request.user)
    item.delete()
    messages.success(request, "Ebook removido do carrinho.")
    return redirect("shopping:cart")


@login_required
@require_POST
def add_to_favorites(request, slug):
    ebook = get_object_or_404(Ebook, slug=slug, is_active=True)
    _, created = Favorite.objects.get_or_create(user=request.user, ebook=ebook)
    if created:
        messages.success(request, f'"{ebook.title}" foi adicionado aos favoritos.')
    else:
        messages.info(request, "Este ebook já está nos seus favoritos.")
    return redirect(_safe_return_url(request, reverse("shopping:favorites")))


@login_required
@require_POST
def remove_from_favorites(request, favorite_id):
    favorite = get_object_or_404(Favorite, pk=favorite_id, user=request.user)
    favorite.delete()
    messages.success(request, "Ebook removido dos favoritos.")
    return redirect("shopping:favorites")


@login_required
@require_POST
def checkout(request):
    cart_items = list(
        CartItem.objects.filter(
            user=request.user,
            ebook__is_active=True,
        ).select_related("ebook")
    )
    if not cart_items:
        messages.info(request, "Adicione um ebook ao carrinho antes de finalizar a compra.")
        return redirect("shopping:cart")

    unavailable = [item.ebook.title for item in cart_items if not item.ebook.digital_file]
    if unavailable:
        logger.warning(
            "Checkout blocked because digital files are missing for user %s: %s",
            request.user.pk,
            ", ".join(unavailable),
        )
        messages.error(
            request,
            "Alguns ebooks ainda não têm o arquivo de leitura disponibilizado. "
            "Avise a loja para concluir a compra.",
        )
        return redirect("shopping:cart")

    total = sum((item.ebook.price for item in cart_items), Decimal("0.00"))
    with transaction.atomic():
        order = Order.objects.create(user=request.user, total=total)
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    ebook=item.ebook,
                    title=item.ebook.title,
                    slug=item.ebook.slug,
                    unit_price=item.ebook.price,
                )
                for item in cart_items
            ]
        )

    try:
        client = MercadoPagoClient()
        preference_id, checkout_url = client.create_preference(order, request)
    except MercadoPagoError as exc:
        order.status = Order.Status.ERROR
        order.save(update_fields=["status"])
        logger.exception("Could not start Mercado Pago checkout for order %s.", order.public_id)
        messages.error(request, str(exc))
        return redirect("shopping:order_result", public_id=order.public_id)

    order.preference_id = preference_id
    order.save(update_fields=["preference_id"])
    return redirect(checkout_url)


@login_required
def order_result(request, public_id):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "payments"),
        public_id=public_id,
        user=request.user,
    )
    payment_id = request.GET.get("payment_id") or request.GET.get("collection_id")
    if payment_id and payment_id.isdigit():
        try:
            payment_data = MercadoPagoClient().get_payment(payment_id)
            order = record_verified_payment(payment_data, expected_order=order)
        except MercadoPagoError:
            logger.exception(
                "Could not verify return payment for order %s.",
                order.public_id,
            )
            messages.info(
                request,
                "Estamos confirmando o pagamento com o Mercado Pago. "
                "Esta página será atualizada quando recebermos a confirmação.",
            )
            order.refresh_from_db()

    return render(request, "shopping/order_result.html", {"order": order})


@csrf_exempt
@require_POST
def mercado_pago_webhook(request):
    secret = getattr(settings, "MERCADO_PAGO_WEBHOOK_SECRET", "")
    if not secret:
        logger.error("Mercado Pago webhook received without a configured webhook secret.")
        return JsonResponse({"error": "webhook_not_configured"}, status=503)

    try:
        notification = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "invalid_json"}, status=400)

    if not isinstance(notification, dict):
        return JsonResponse({"error": "invalid_notification"}, status=400)

    event_type = notification.get("type") or request.GET.get("type")
    if event_type != "payment":
        return HttpResponse(status=200)

    data = notification.get("data") or {}
    if not isinstance(data, dict):
        return JsonResponse({"error": "invalid_payment_data"}, status=400)
    payment_id = str(data.get("id") or request.GET.get("data.id") or "")
    if not payment_id.isdigit():
        return JsonResponse({"error": "invalid_payment_id"}, status=400)

    if not verify_webhook_signature(
        request.headers.get("x-signature", ""),
        request.headers.get("x-request-id", ""),
        payment_id,
        secret,
    ):
        logger.warning("Rejected Mercado Pago webhook with an invalid signature.")
        return JsonResponse({"error": "invalid_signature"}, status=401)

    try:
        payment_data = MercadoPagoClient().get_payment(payment_id)
        record_verified_payment(payment_data)
    except MercadoPagoError:
        logger.exception("Could not verify Mercado Pago webhook payment %s.", payment_id)
        return JsonResponse({"error": "payment_verification_failed"}, status=502)

    return HttpResponse(status=200)


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "shopping/order_history.html", {"orders": orders})


@login_required
def digital_library(request):
    purchased_items = (
        OrderItem.objects.filter(
            order__user=request.user,
            order__status=Order.Status.PAID,
        )
        .select_related("order", "ebook")
        .order_by("-order__paid_at", "title")
    )
    return render(
        request,
        "shopping/library.html",
        {"purchased_items": purchased_items},
    )


@login_required
@never_cache
def download_ebook(request, item_id):
    item = get_object_or_404(
        OrderItem.objects.select_related("ebook", "order"),
        pk=item_id,
        order__user=request.user,
        order__status=Order.Status.PAID,
    )
    if item.ebook is None or not item.ebook.digital_file:
        raise Http404("O arquivo deste ebook não está disponível.")

    try:
        ebook_file = item.ebook.digital_file.open("rb")
    except OSError as exc:
        logger.exception("Could not open digital file for order item %s.", item.pk)
        raise Http404("O arquivo deste ebook não está disponível.") from exc

    filename = PurePosixPath(item.ebook.digital_file.name).name
    return FileResponse(ebook_file, as_attachment=True, filename=filename)
