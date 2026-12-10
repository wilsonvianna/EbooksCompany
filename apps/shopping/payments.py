import hashlib
import hmac
import json
import logging
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.urls import reverse

from .models import CartItem, Order, Payment

logger = logging.getLogger(__name__)


class MercadoPagoError(Exception):
    pass


class MercadoPagoClient:
    api_url = "https://api.mercadopago.com"
    timeout = 15

    def __init__(self):
        self.access_token = getattr(settings, "MERCADO_PAGO_ACCESS_TOKEN", "")
        if not self.access_token:
            raise MercadoPagoError(
                "O pagamento ainda não está configurado. Defina MERCADO_PAGO_ACCESS_TOKEN."
            )

    def _request(self, method, path, payload=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.api_url}{path}",
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
                if not isinstance(data, dict):
                    raise MercadoPagoError(
                        "O Mercado Pago retornou uma resposta inválida."
                    )
                return data
        except HTTPError as exc:
            logger.warning(
                "Mercado Pago request failed with HTTP %s.",
                exc.code,
            )
            raise MercadoPagoError(
                "O Mercado Pago não conseguiu processar a solicitação."
            ) from exc
        except (URLError, TimeoutError) as exc:
            reason = exc.reason if isinstance(exc, URLError) else exc
            logger.warning("Mercado Pago is unreachable: %s", reason)
            raise MercadoPagoError(
                "Não foi possível conectar ao Mercado Pago. Tente novamente."
            ) from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error("Mercado Pago returned an invalid JSON response.")
            raise MercadoPagoError(
                "O Mercado Pago retornou uma resposta inválida."
            ) from exc

    def create_preference(self, order, request):
        result_url = request.build_absolute_uri(
            reverse("shopping:order_result", kwargs={"public_id": order.public_id})
        )
        notification_url = getattr(settings, "MERCADO_PAGO_NOTIFICATION_URL", "")
        if not notification_url:
            notification_url = request.build_absolute_uri(
                reverse("shopping:mercado_pago_webhook")
            )

        payload = {
            "items": [
                {
                    "id": item.slug,
                    "title": item.title,
                    "quantity": 1,
                    "currency_id": order.currency,
                    "unit_price": float(item.unit_price),
                }
                for item in order.items.all()
            ],
            "external_reference": str(order.public_id),
            "metadata": {"order_id": str(order.public_id)},
            "back_urls": {
                "success": result_url,
                "pending": result_url,
                "failure": result_url,
            },
            "notification_url": notification_url,
            "auto_return": "approved",
            "statement_descriptor": "EBOOKS COMPANY",
        }
        if order.user.email:
            payload["payer"] = {"email": order.user.email}

        preference = self._request("POST", "/checkout/preferences", payload)
        preference_id = preference.get("id")
        sandbox = getattr(settings, "MERCADO_PAGO_SANDBOX", True)
        checkout_url = preference.get(
            "sandbox_init_point" if sandbox else "init_point"
        )
        if not preference_id or not checkout_url:
            logger.error("Mercado Pago preference response omitted id or checkout URL.")
            raise MercadoPagoError(
                "Não foi possível iniciar o checkout. Tente novamente."
            )

        return preference_id, checkout_url

    def get_payment(self, payment_id):
        if not payment_id.isascii() or not payment_id.isdigit():
            raise MercadoPagoError("O identificador do pagamento é inválido.")
        return self._request("GET", f"/v1/payments/{quote(payment_id, safe='')}")


def verify_webhook_signature(signature_header, request_id, payment_id, secret):
    if not signature_header or not request_id or not payment_id or not secret:
        return False

    signature_parts = {}
    for part in signature_header.split(","):
        key, separator, value = part.strip().partition("=")
        if separator:
            signature_parts[key] = value
    timestamp = signature_parts.get("ts")
    received_signature = signature_parts.get("v1")
    if not timestamp or not received_signature:
        return False

    manifest = f"id:{payment_id.lower()};request-id:{request_id};ts:{timestamp};"
    expected_signature = hmac.new(
        secret.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected_signature, received_signature)


def record_verified_payment(payment_data, expected_order=None):
    external_reference = payment_data.get("external_reference")
    payment_id = str(payment_data.get("id", ""))
    if (
        not payment_id.isascii()
        or not payment_id.isdigit()
        or not isinstance(external_reference, str)
        or not external_reference
    ):
        raise MercadoPagoError("O pagamento não contém a referência do pedido.")

    try:
        amount = Decimal(str(payment_data["transaction_amount"])).quantize(
            Decimal("0.01")
        )
    except (KeyError, InvalidOperation, TypeError) as exc:
        raise MercadoPagoError("O pagamento retornou um valor inválido.") from exc
    if not amount.is_finite() or amount < 0:
        raise MercadoPagoError("O pagamento retornou um valor inválido.")

    currency = payment_data.get("currency_id")
    status = payment_data.get("status")
    if (
        not isinstance(status, str)
        or not status
        or len(status) > 32
        or not isinstance(currency, str)
        or len(currency) != 3
    ):
        raise MercadoPagoError("O pagamento retornou dados incompletos.")

    with transaction.atomic():
        try:
            order = Order.objects.select_for_update().get(public_id=external_reference)
        except (Order.DoesNotExist, ValueError) as exc:
            raise MercadoPagoError("O pagamento não corresponde a um pedido válido.") from exc

        if expected_order is not None and order.pk != expected_order.pk:
            raise MercadoPagoError("O pagamento pertence a outro pedido.")
        if amount != order.total or currency != order.currency:
            logger.error(
                "Payment amount/currency mismatch for order %s.",
                order.public_id,
            )
            raise MercadoPagoError("O valor do pagamento não corresponde ao pedido.")

        Payment.objects.update_or_create(
            gateway_payment_id=payment_id,
            defaults={
                "order": order,
                "status": status,
                "status_detail": str(payment_data.get("status_detail") or "")[:100],
                "amount": amount,
                "currency": currency,
            },
        )

        if status == "approved":
            if order.status != Order.Status.REFUNDED:
                order.mark_paid()
                CartItem.objects.filter(
                    user=order.user,
                    ebook_id__in=order.items.values_list("ebook_id", flat=True),
                ).delete()
        else:
            status_map = {
                "rejected": Order.Status.REJECTED,
                "cancelled": Order.Status.CANCELLED,
                "refunded": Order.Status.REFUNDED,
                "charged_back": Order.Status.REFUNDED,
                "pending": Order.Status.PENDING,
                "in_process": Order.Status.PENDING,
                "authorized": Order.Status.PENDING,
            }
            updated_status = status_map.get(status)
            can_revoke_paid_order = updated_status == Order.Status.REFUNDED
            if (
                updated_status
                and order.status != updated_status
                and (order.status != Order.Status.PAID or can_revoke_paid_order)
            ):
                order.status = updated_status
                order.save(update_fields=["status"])

    return order
