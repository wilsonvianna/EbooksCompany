from django import forms

from .models import UserProfile


class UserProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        label="Nome",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label="Sobrenome",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "family-name"}),
    )
    email = forms.EmailField(
        label="E-mail",
        required=False,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )

    class Meta:
        model = UserProfile
        fields = (
            "phone",
            "cpf",
            "postal_code",
            "street",
            "address_number",
            "address_complement",
            "neighborhood",
            "city",
            "state",
        )
        widgets = {
            "phone": forms.TelInput(attrs={"autocomplete": "tel"}),
            "cpf": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
            "postal_code": forms.TextInput(
                {
                    "inputmode": "numeric",
                    "autocomplete": "postal-code",
                    "placeholder": "00000-000",
                    "pattern": r"\d{5}-?\d{3}",
                }
            ),
            "street": forms.TextInput(attrs={"autocomplete": "street-address"}),
            "address_number": forms.TextInput(attrs={"autocomplete": "address-line2"}),
            "address_complement": forms.TextInput(attrs={"autocomplete": "address-line2"}),
            "neighborhood": forms.TextInput(),
            "city": forms.TextInput(attrs={"autocomplete": "address-level2"}),
            "state": forms.Select(
                attrs={"autocomplete": "address-level1"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["email"].initial = self.instance.user.email

    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.user.first_name = self.cleaned_data["first_name"]
        profile.user.last_name = self.cleaned_data["last_name"]
        profile.user.email = self.cleaned_data["email"]

        if commit:
            profile.user.save(update_fields=["first_name", "last_name", "email"])
            profile.save()

        return profile
