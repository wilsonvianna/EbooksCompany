from django import forms

from .models import Ebook


class EbookForm(forms.ModelForm):
    class Meta:
        model = Ebook
        fields = (
            "title",
            "slug",
            "category",
            "description",
            "price",
            "cover",
            "digital_file",
            "is_active",
        )
        widgets = {
            "title": forms.TextInput(attrs={"class": "admin-field__input"}),
            "slug": forms.TextInput(attrs={"class": "admin-field__input"}),
            "category": forms.Select(attrs={"class": "admin-field__input"}),
            "description": forms.Textarea(
                attrs={"class": "admin-field__input", "rows": 5}
            ),
            "price": forms.NumberInput(
                attrs={"class": "admin-field__input", "step": "0.01", "min": "0"}
            ),
            "cover": forms.ClearableFileInput(attrs={"class": "admin-field__input"}),
            "digital_file": forms.ClearableFileInput(
                attrs={"class": "admin-field__input"}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "admin-field__checkbox"}),
        }
