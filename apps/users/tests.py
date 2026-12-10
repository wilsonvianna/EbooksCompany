from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class UserProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="leitor",
            password="senha-forte-123",
            first_name="Ana",
            last_name="Leitora",
            email="ana@example.com",
        )
        self.url = reverse("users:profile")

    def test_profile_requires_authentication(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")

    def test_authenticated_navigation_links_to_profile(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("EbooksPages:home"))

        self.assertContains(response, 'class="site-nav__greeting dropdown-toggle"')
        self.assertContains(response, reverse("users:profile"))
        self.assertContains(response, "Meu perfil")
        self.assertContains(response, "css/site.css?v=4")

    def test_profile_displays_account_and_address_fields(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "users/profile.html")
        self.assertContains(response, "ana@example.com")
        self.assertContains(response, "Endereço de entrega")
        self.assertContains(response, "CEP")
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

    def test_profile_saves_personal_and_address_information(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            {
                "first_name": "Ana Maria",
                "last_name": "Leitora Silva",
                "email": "ana.maria@example.com",
                "phone": "(11) 99999-1234",
                "cpf": "123.456.789-09",
                "postal_code": "01001-000",
                "street": "Rua das Ideias",
                "address_number": "42",
                "address_complement": "Apto 5",
                "neighborhood": "Centro",
                "city": "São Paulo",
                "state": "SP",
            },
        )

        self.assertRedirects(response, self.url)
        self.user.refresh_from_db()
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(self.user.first_name, "Ana Maria")
        self.assertEqual(self.user.email, "ana.maria@example.com")
        self.assertEqual(profile.postal_code, "01001-000")
        self.assertEqual(profile.street, "Rua das Ideias")
        self.assertEqual(profile.state, "SP")

    def test_invalid_cpf_is_not_saved(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"cpf": "123"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Informe um CPF com 11 dígitos.")
        self.assertFalse(UserProfile.objects.get(user=self.user).cpf)
