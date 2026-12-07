from django.test import TestCase


class IndexViewTests(TestCase):
    def test_home_displays_index_page(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "index.html")
        self.assertContains(response, "<h1>Pé na Estrada</h1>")


class LoginTemplateTests(TestCase):
    def test_login_form_is_rendered_with_crispy_bootstrap5(self):
        response = self.client.get("/accounts/login/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "registration/login.html")
        self.assertContains(response, "form-control")
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
