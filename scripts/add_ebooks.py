import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

import django

django.setup()

from apps.Product.models import Ebook


EBOOKS = [
    {
        "title": "Ideias que Transformam",
        "slug": "ideias-que-transformam",
        "category": Ebook.Category.CREATIVITY,
        "description": (
            "Um guia ilustrado para desenvolver ideias, transformar conhecimento "
            "em projetos e levar boas iniciativas adiante."
        ),
        "price": "39.90",
    },
    {
        "title": "Marketing para Pequenos Negócios",
        "slug": "marketing-para-pequenos-negocios",
        "category": Ebook.Category.BUSINESS,
        "description": (
            "Estratégias práticas para entender seu público, comunicar valor "
            "e divulgar um pequeno negócio com consistência."
        ),
        "price": "34.90",
    },
    {
        "title": "Hábitos para uma Vida Mais Produtiva",
        "slug": "habitos-vida-produtiva",
        "category": Ebook.Category.PERSONAL,
        "description": (
            "Um roteiro acessível para criar hábitos sustentáveis, organizar "
            "a rotina e avançar em objetivos pessoais."
        ),
        "price": "29.90",
    },
    {
        "title": "Primeiros Passos em Tecnologia",
        "slug": "primeiros-passos-tecnologia",
        "category": Ebook.Category.TECHNOLOGY,
        "description": (
            "Conceitos essenciais de tecnologia e inovação explicados de forma "
            "clara para quem está começando."
        ),
        "price": "44.90",
    },
    {
        "title": "Carreira com Propósito",
        "slug": "carreira-com-proposito",
        "category": Ebook.Category.CAREER,
        "description": (
            "Ferramentas para planejar os próximos passos profissionais, "
            "fortalecer competências e construir uma carreira com propósito."
        ),
        "price": "32.90",
    },
    {
        "title": "Empreender com Planejamento",
        "slug": "empreender-com-planejamento",
        "category": Ebook.Category.ENTREPRENEURSHIP,
        "description": (
            "Um guia introdutório para validar uma ideia, estruturar um plano "
            "e começar um negócio com mais clareza."
        ),
        "price": "37.90",
    },
]


def main():
    created_count = 0
    updated_count = 0

    for ebook_data in EBOOKS:
        _, created = Ebook.objects.update_or_create(
            slug=ebook_data["slug"],
            defaults={**ebook_data, "is_active": True},
        )
        if created:
            created_count += 1
        else:
            updated_count += 1

    print(
        f"Carga concluída: {created_count} ebooks adicionados, "
        f"{updated_count} atualizados."
    )


if __name__ == "__main__":
    main()
