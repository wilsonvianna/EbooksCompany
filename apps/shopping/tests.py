import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from apps.Product.models import Ebook

from .models import CartItem, Favorite, Order, OrderItem, Payment
from .payments import (
    MercadoPagoClient,
    MercadoPagoError,
    record_verified_payment,
    verify_webhook_signature,
)


class ShoppingTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="reader",
            password="reader-password-123",
        )
        self.other_user = user_model.objects.create_user(
            username="other-reader",
            password="other-password-123",
        )
        self.ebook = Ebook.objects.create(
            title="Leitura favorita",
            slug="leitura-favorita",
            category=Ebook.Category.CREATIVITY,
            description="Uma descrição de teste.",
            price="29.90",
        )

    def test_cart_and_favorites_require_login(self):
        for route_name in ("shopping:cart", "shopping:favorites"):
            response = self.client.get(reverse(route_name))
            self.assertRedirects(
                response,
                f"{reverse('login')}?next={reverse(route_name)}",
            )

    def test_add_ebook_to_cart_is_idempotent(self):
        self.client.force_login(self.user)
        url = reverse("shopping:add_to_cart", kwargs={"slug": self.ebook.slug})

        first_response = self.client.post(url, {"next": reverse("product:list")})
        second_response = self.client.post(url, {"next": reverse("product:list")})

        self.assertRedirects(first_response, reverse("product:list"))
        self.assertRedirects(second_response, reverse("product:list"))
        self.assertEqual(CartItem.objects.filter(user=self.user, ebook=self.ebook).count(), 1)

    def test_add_favorite_is_idempotent_and_count_is_shown(self):
        self.client.force_login(self.user)
        url = reverse("shopping:add_to_favorites", kwargs={"slug": self.ebook.slug})

        self.client.post(url, {"next": reverse("product:list")})
        self.client.post(url, {"next": reverse("product:list")})
        response = self.client.get(reverse("product:list"))

        self.assertEqual(Favorite.objects.filter(user=self.user, ebook=self.ebook).count(), 1)
        self.assertContains(response, reverse("shopping:favorites"))
        self.assertContains(response, "Favoritos")
        self.assertEqual(response.context["favorite_item_count"], 1)

    def test_cart_displays_subtotal_and_can_remove_own_item(self):
        item = CartItem.objects.create(user=self.user, ebook=self.ebook)
        self.client.force_login(self.user)

        response = self.client.get(reverse("shopping:cart"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["cart_total"], Decimal("29.90"))

        remove_response = self.client.post(
            reverse("shopping:remove_from_cart", kwargs={"item_id": item.pk})
        )
        self.assertRedirects(remove_response, reverse("shopping:cart"))
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_user_cannot_remove_another_users_cart_item_or_favorite(self):
        cart_item = CartItem.objects.create(user=self.other_user, ebook=self.ebook)
        favorite = Favorite.objects.create(user=self.other_user, ebook=self.ebook)
        self.client.force_login(self.user)

        cart_response = self.client.post(
            reverse("shopping:remove_from_cart", kwargs={"item_id": cart_item.pk})
        )
        favorite_response = self.client.post(
            reverse("shopping:remove_from_favorites", kwargs={"favorite_id": favorite.pk})
        )

        self.assertEqual(cart_response.status_code, 404)
        self.assertEqual(favorite_response.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=cart_item.pk).exists())
        self.assertTrue(Favorite.objects.filter(pk=favorite.pk).exists())

    def test_inactive_ebook_cannot_be_added_to_cart_or_favorites(self):
        self.ebook.is_active = False
        self.ebook.save()
        self.client.force_login(self.user)

        cart_response = self.client.post(
            reverse("shopping:add_to_cart", kwargs={"slug": self.ebook.slug})
        )
        favorite_response = self.client.post(
            reverse("shopping:add_to_favorites", kwargs={"slug": self.ebook.slug})
        )

        self.assertEqual(cart_response.status_code, 404)
        self.assertEqual(favorite_response.status_code, 404)
        self.assertFalse(CartItem.objects.exists())
        self.assertFalse(Favorite.objects.exists())

    def test_cart_rejects_non_post_mutation(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("shopping:add_to_cart", kwargs={"slug": self.ebook.slug})
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(CartItem.objects.exists())


class PurchaseFlowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="buyer-password-123",
        )
        self.other_user = user_model.objects.create_user(
            username="other-buyer",
            password="other-password-123",
        )
        self.ebook = Ebook.objects.create(
            title="Ebook para compra",
            slug="ebook-para-compra",
            category=Ebook.Category.CREATIVITY,
            description="Conteúdo do ebook.",
            price="42.50",
        )
        self.cart_item = CartItem.objects.create(user=self.user, ebook=self.ebook)
        self.client.force_login(self.user)

    def _make_order(self, user=None, status=Order.Status.PENDING):
        order = Order.objects.create(
            user=user or self.user,
            total=Decimal("42.50"),
            status=status,
        )
        item = OrderItem.objects.create(
            order=order,
            ebook=self.ebook,
            title=self.ebook.title,
            slug=self.ebook.slug,
            unit_price=self.ebook.price,
        )
        return order, item

    @override_settings(MERCADO_PAGO_ACCESS_TOKEN="test-access-token")
    @patch(
        "apps.shopping.views.MercadoPagoClient.create_preference",
        return_value=("preference-123", "https://sandbox.mercadopago.test/checkout"),
    )
    def test_checkout_creates_order_snapshot_and_redirects_to_gateway(
        self,
        create_preference,
    ):
        self.ebook.digital_file = "ebooks/files/ebook.epub"
        self.ebook.save(update_fields=["digital_file"])

        response = self.client.post(reverse("shopping:checkout"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            "https://sandbox.mercadopago.test/checkout",
        )
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.total, Decimal("42.50"))
        self.assertEqual(order.preference_id, "preference-123")
        self.assertEqual(order.items.get().title, self.ebook.title)
        create_preference.assert_called_once()

    def test_checkout_requires_ebook_file_before_creating_order(self):
        response = self.client.post(reverse("shopping:checkout"))

        self.assertRedirects(response, reverse("shopping:cart"))
        self.assertFalse(Order.objects.exists())
        self.assertTrue(CartItem.objects.filter(pk=self.cart_item.pk).exists())

    @override_settings(MERCADO_PAGO_ACCESS_TOKEN="test-access-token")
    def test_result_uses_provider_payment_data_not_return_status(self):
        order, _ = self._make_order()
        payment_data = {
            "id": 501,
            "external_reference": str(order.public_id),
            "status": "approved",
            "status_detail": "accredited",
            "transaction_amount": 42.5,
            "currency_id": "BRL",
        }

        with patch.object(MercadoPagoClient, "get_payment", return_value=payment_data):
            response = self.client.get(
                reverse("shopping:order_result", kwargs={"public_id": order.public_id}),
                {"payment_id": "501", "status": "rejected"},
            )

        order.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertTrue(Payment.objects.filter(gateway_payment_id="501").exists())
        self.assertFalse(CartItem.objects.filter(pk=self.cart_item.pk).exists())

    def test_approved_payment_is_idempotent_and_creates_library_access(self):
        order, item = self._make_order()
        payment_data = {
            "id": 502,
            "external_reference": str(order.public_id),
            "status": "approved",
            "status_detail": "accredited",
            "transaction_amount": "42.50",
            "currency_id": "BRL",
        }

        record_verified_payment(payment_data)
        record_verified_payment(payment_data)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(Payment.objects.filter(order=order).count(), 1)
        self.assertEqual(
            OrderItem.objects.filter(
                pk=item.pk,
                order__user=self.user,
                order__status=Order.Status.PAID,
            ).count(),
            1,
        )
        self.assertFalse(CartItem.objects.filter(pk=self.cart_item.pk).exists())

    def test_payment_amount_mismatch_does_not_grant_library_access(self):
        order, _ = self._make_order()
        payment_data = {
            "id": 503,
            "external_reference": str(order.public_id),
            "status": "approved",
            "transaction_amount": "1.00",
            "currency_id": "BRL",
        }

        with self.assertRaisesRegex(MercadoPagoError, "valor do pagamento"):
            record_verified_payment(payment_data)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertFalse(Payment.objects.filter(order=order).exists())

    def test_library_and_order_result_are_private_to_the_buyer(self):
        order, item = self._make_order(user=self.other_user, status=Order.Status.PAID)
        self.client.force_login(self.user)

        library_response = self.client.get(reverse("shopping:library"))
        order_response = self.client.get(
            reverse("shopping:order_result", kwargs={"public_id": order.public_id})
        )
        download_response = self.client.get(
            reverse("shopping:download_ebook", kwargs={"item_id": item.pk})
        )

        self.assertNotContains(library_response, item.title)
        self.assertEqual(order_response.status_code, 404)
        self.assertEqual(download_response.status_code, 404)

    @patch("apps.shopping.views.FileResponse")
    @patch("django.db.models.fields.files.FieldFile.open", return_value=ContentFile(b"ebook"))
    def test_paid_buyer_can_download_the_entitled_ebook(self, open_file, file_response):
        _, item = self._make_order(status=Order.Status.PAID)
        item.ebook.digital_file = "ebooks/files/ebook.epub"
        item.ebook.save(update_fields=["digital_file"])
        file_response.return_value = HttpResponse()

        response = self.client.get(
            reverse("shopping:download_ebook", kwargs={"item_id": item.pk})
        )

        self.assertIs(response, file_response.return_value)
        file_response.assert_called_once()
        self.assertEqual(file_response.call_args.kwargs["as_attachment"], True)
        open_file.assert_called_once_with("rb")

    @override_settings(MERCADO_PAGO_WEBHOOK_SECRET="webhook-secret")
    def test_webhook_rejects_invalid_signature(self):
        response = self.client.post(
            reverse("shopping:mercado_pago_webhook"),
            data=json.dumps({"type": "payment", "data": {"id": "504"}}),
            content_type="application/json",
            HTTP_X_SIGNATURE="ts=123,v1=invalid",
            HTTP_X_REQUEST_ID="request-504",
        )

        self.assertEqual(response.status_code, 401)

    @override_settings(
        MERCADO_PAGO_WEBHOOK_SECRET="webhook-secret",
        MERCADO_PAGO_ACCESS_TOKEN="test-access-token",
    )
    @patch.object(
        MercadoPagoClient,
        "get_payment",
        autospec=True,
    )
    def test_webhook_verifies_signature_and_fetches_payment_from_gateway(
        self,
        get_payment,
    ):
        order, _ = self._make_order()
        payment_id = "505"
        request_id = "request-505"
        timestamp = "1704908010"
        manifest = f"id:{payment_id};request-id:{request_id};ts:{timestamp};"
        signature = hmac.new(
            b"webhook-secret",
            manifest.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        get_payment.return_value = {
            "id": int(payment_id),
            "external_reference": str(order.public_id),
            "status": "approved",
            "status_detail": "accredited",
            "transaction_amount": "42.50",
            "currency_id": "BRL",
        }

        response = self.client.post(
            reverse("shopping:mercado_pago_webhook"),
            data=json.dumps({"type": "payment", "data": {"id": payment_id}}),
            content_type="application/json",
            HTTP_X_SIGNATURE=f"ts={timestamp},v1={signature}",
            HTTP_X_REQUEST_ID=request_id,
        )

        order.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(order.status, Order.Status.PAID)
        get_payment.assert_called_once()

    @override_settings(
        MERCADO_PAGO_ACCESS_TOKEN="test-access-token",
        MERCADO_PAGO_SANDBOX=True,
    )
    def test_preference_contains_order_reference_and_secure_return_urls(self):
        order, _ = self._make_order()
        factory = RequestFactory()
        request = factory.post("/shopping/checkout/")
        request.user = self.user
        client = MercadoPagoClient()

        with patch.object(
            client,
            "_request",
            return_value={
                "id": "preference-506",
                "init_point": "https://mercadopago.test/live",
                "sandbox_init_point": "https://mercadopago.test/sandbox",
            },
        ) as api_request:
            preference_id, checkout_url = client.create_preference(order, request)

        payload = api_request.call_args.args[2]
        self.assertEqual(preference_id, "preference-506")
        self.assertEqual(checkout_url, "https://mercadopago.test/sandbox")
        self.assertEqual(payload["external_reference"], str(order.public_id))
        self.assertIn(f"/shopping/orders/{order.public_id}/", payload["back_urls"]["success"])
        self.assertIn("mercado-pago/webhook", payload["notification_url"])

    @override_settings(
        MERCADO_PAGO_ACCESS_TOKEN="test-access-token",
        MERCADO_PAGO_SANDBOX=True,
    )
    def test_sandbox_checkout_never_falls_back_to_live_checkout_url(self):
        order, _ = self._make_order()
        request = RequestFactory().post("/shopping/checkout/")
        request.user = self.user
        client = MercadoPagoClient()

        with patch.object(
            client,
            "_request",
            return_value={
                "id": "preference-no-sandbox-url",
                "init_point": "https://mercadopago.test/live",
            },
        ):
            with self.assertRaisesRegex(MercadoPagoError, "iniciar o checkout"):
                client.create_preference(order, request)

    @override_settings(MERCADO_PAGO_ACCESS_TOKEN="test-access-token")
    @patch("apps.shopping.payments.urlopen")
    def test_api_requests_use_the_configured_bearer_token(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"{}"
        urlopen.return_value = response
        client = MercadoPagoClient()

        client._request("GET", "/v1/payments/509")

        api_request = urlopen.call_args.args[0]
        self.assertEqual(api_request.get_header("Authorization"), "Bearer test-access-token")

    def test_refund_revokes_access_from_a_previously_paid_order(self):
        order, _ = self._make_order(status=Order.Status.PAID)
        payment_data = {
            "id": 508,
            "external_reference": str(order.public_id),
            "status": "refunded",
            "transaction_amount": "42.50",
            "currency_id": "BRL",
        }

        record_verified_payment(payment_data)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUNDED)

    def test_late_approved_notification_does_not_restore_refunded_order_access(self):
        order, _ = self._make_order(status=Order.Status.REFUNDED)
        payment_data = {
            "id": 510,
            "external_reference": str(order.public_id),
            "status": "approved",
            "transaction_amount": "42.50",
            "currency_id": "BRL",
        }

        record_verified_payment(payment_data)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUNDED)

    def test_webhook_signature_helper_uses_constant_signature_format(self):
        manifest = "id:507;request-id:req-507;ts:123456;"
        signature = hmac.new(
            b"hook-secret",
            manifest.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        self.assertTrue(
            verify_webhook_signature(
                f"ts=123456,v1={signature}",
                "req-507",
                "507",
                "hook-secret",
            )
        )
        self.assertFalse(
            verify_webhook_signature(
                f"ts=123456,v1={signature}",
                "wrong-request",
                "507",
                "hook-secret",
            )
        )
