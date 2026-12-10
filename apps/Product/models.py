from django.db import models

from .storage import PrivateEbookStorage


class Ebook(models.Model):
    class Category(models.TextChoices):
        BUSINESS = "business", "Marketing e negócios"
        PERSONAL = "personal", "Desenvolvimento pessoal"
        TECHNOLOGY = "technology", "Tecnologia e inovação"
        CAREER = "career", "Carreira e produtividade"
        CREATIVITY = "creativity", "Criatividade e ideias"
        ENTREPRENEURSHIP = "entrepreneurship", "Empreendedorismo"

    title = models.CharField("título", max_length=180)
    slug = models.SlugField("endereço", max_length=200, unique=True)
    category = models.CharField("categoria", max_length=24, choices=Category.choices)
    description = models.TextField("descrição")
    price = models.DecimalField("preço", max_digits=8, decimal_places=2)
    cover = models.ImageField("capa", upload_to="ebooks/", blank=True)
    digital_file = models.FileField(
        "arquivo digital",
        upload_to="ebooks/files/",
        blank=True,
        storage=PrivateEbookStorage(),
    )
    is_active = models.BooleanField("publicado", default=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "ebook"
        verbose_name_plural = "ebooks"

    def __str__(self):
        return self.title
