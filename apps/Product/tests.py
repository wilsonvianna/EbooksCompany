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
