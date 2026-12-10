import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.Product.models import Ebook


class CartItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="usuário",
    )
    ebook = models.ForeignKey(
        Ebook,
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="ebook",
    )
    added_at = models.DateTimeField("adicionado em", auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "ebook"], name="unique_user_cart_ebook")
        ]
        verbose_name = "item do carrinho"
        verbose_name_plural = "itens do carrinho"

    def __str__(self):
        return f"{self.ebook} no carrinho de {self.user}"


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="usuário",
    )
    ebook = models.ForeignKey(
        Ebook,
        on_delete=models.CASCADE,
        related_name="favorited_by",
        verbose_name="ebook",
    )
    added_at = models.DateTimeField("adicionado em", auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "ebook"], name="unique_user_favorite_ebook")
        ]
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"

    def __str__(self):
        return f"{self.ebook} nos favoritos de {self.user}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando pagamento"
        PAID = "paid", "Pago"
        REJECTED = "rejected", "Pagamento recusado"
        CANCELLED = "cancelled", "Cancelado"
        REFUNDED = "refunded", "Reembolsado"
        ERROR = "error", "Erro ao iniciar pagamento"

    public_id = models.UUIDField("identificador público", default=uuid.uuid4, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ebook_orders",
        verbose_name="usuário",
    )
    status = models.CharField(
        "status",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    total = models.DecimalField("total", max_digits=10, decimal_places=2)
    currency = models.CharField("moeda", max_length=3, default="BRL")
    preference_id = models.CharField("preferência Mercado Pago", max_length=100, blank=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    paid_at = models.DateTimeField("pago em", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"

    def __str__(self):
        return f"Pedido {self.public_id} - {self.get_status_display()}"

    def mark_paid(self):
        if self.status != self.Status.PAID:
            self.status = self.Status.PAID
            self.paid_at = timezone.now()
            self.save(update_fields=["status", "paid_at"])


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="pedido",
    )
    ebook = models.ForeignKey(
        Ebook,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
        verbose_name="ebook",
    )
    title = models.CharField("título comprado", max_length=180)
    slug = models.SlugField("endereço do ebook", max_length=200)
    unit_price = models.DecimalField("preço unitário", max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["id"]
        verbose_name = "item do pedido"
        verbose_name_plural = "itens do pedido"

    def __str__(self):
        return self.title


class Payment(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="pedido",
    )
    gateway_payment_id = models.CharField("pagamento Mercado Pago", max_length=100, unique=True)
    status = models.CharField("status no provedor", max_length=32)
    status_detail = models.CharField("detalhe do status", max_length=100, blank=True)
    amount = models.DecimalField("valor informado", max_digits=10, decimal_places=2)
    currency = models.CharField("moeda", max_length=3)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "pagamento"
        verbose_name_plural = "pagamentos"

    def __str__(self):
        return f"Pagamento {self.gateway_payment_id} ({self.status})"
