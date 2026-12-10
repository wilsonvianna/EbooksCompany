from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Ebook


class EbookCatalogTests(TestCase):
    def setUp(self):
        self.ebook = Ebook.objects.create(
            title="Marketing para pequenos negócios",
            slug="marketing-pequenos-negocios",
            category=Ebook.Category.BUSINESS,
            description="Um guia prático para planejar a comunicação da sua marca.",
            price="39.90",
        )

    def test_catalog_lists_active_ebooks(self):
        response = self.client.get(reverse("product:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.ebook.title)

    def test_catalog_filters_by_category(self):
        response = self.client.get(
            reverse("product:list"),
            {"categoria": Ebook.Category.BUSINESS},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.ebook.title)

    def test_ebook_detail_uses_slug_route(self):
        response = self.client.get(
            reverse("product:detail", kwargs={"slug": self.ebook.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.ebook.title)

    def test_unpublished_ebook_is_not_in_catalog_or_detail(self):
        self.ebook.is_active = False
        self.ebook.save()

        listing = self.client.get(reverse("product:list"))
        detail = self.client.get(
            reverse("product:detail", kwargs={"slug": self.ebook.slug})
        )

        self.assertNotContains(listing, self.ebook.title)
        self.assertEqual(detail.status_code, 404)


class EbookManagementTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.superuser = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin-password-123",
        )
        self.customer = user_model.objects.create_user(
            username="cliente",
            email="cliente@example.com",
            password="customer-password-123",
        )
        self.manage_url = reverse("product:manage")
        self.create_url = reverse("product:create")

    def test_management_requires_authentication(self):
        response = self.client.get(self.manage_url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.manage_url}",
        )

    def test_regular_user_cannot_access_product_management(self):
        self.client.force_login(self.customer)

        response = self.client.get(self.manage_url)
        create_response = self.client.get(self.create_url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(create_response.status_code, 403)

    def test_superuser_sees_product_management_option(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("EbooksPages:home"))

        self.assertContains(response, "Gerenciar produtos")
        self.assertContains(response, self.manage_url)

    def test_regular_user_does_not_see_product_management_option(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("EbooksPages:home"))

        self.assertNotContains(response, "Gerenciar produtos")

    def test_superuser_can_create_edit_and_delete_ebook(self):
        self.client.force_login(self.superuser)

        create_response = self.client.post(
            self.create_url,
            {
                "title": "Ebook de teste",
                "slug": "ebook-de-teste",
                "category": Ebook.Category.BUSINESS,
                "description": "Descrição para teste do gerenciamento.",
                "price": "25.90",
                "is_active": True,
            },
        )
        self.assertRedirects(create_response, self.manage_url)
        ebook = Ebook.objects.get(slug="ebook-de-teste")

        edit_response = self.client.post(
            reverse("product:update", kwargs={"slug": ebook.slug}),
            {
                "title": "Ebook atualizado",
                "slug": ebook.slug,
                "category": Ebook.Category.CREATIVITY,
                "description": "Descrição atualizada para teste.",
                "price": "31.50",
                "is_active": False,
            },
        )
        self.assertRedirects(edit_response, self.manage_url)
        ebook.refresh_from_db()
        self.assertEqual(ebook.title, "Ebook atualizado")
        self.assertFalse(ebook.is_active)

        delete_response = self.client.post(
            reverse("product:delete", kwargs={"slug": ebook.slug})
        )
        self.assertRedirects(delete_response, self.manage_url)
        self.assertFalse(Ebook.objects.filter(pk=ebook.pk).exists())
