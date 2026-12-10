from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import EbookForm

from .models import Ebook


class SuperuserRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_superuser


class EbookManageListView(SuperuserRequiredMixin, ListView):
    model = Ebook
    template_name = "Product/manage_list.html"
    context_object_name = "ebooks"
    ordering = ("title",)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_count"] = Ebook.objects.filter(is_active=True).count()
        context["inactive_count"] = Ebook.objects.filter(is_active=False).count()
        return context


class EbookCreateView(SuperuserRequiredMixin, CreateView):
    model = Ebook
    form_class = EbookForm
    template_name = "Product/manage_form.html"
    extra_context = {
        "page_title": "Adicionar ebook",
        "submit_label": "Cadastrar ebook",
    }
    success_url = reverse_lazy("product:manage")


class EbookUpdateView(SuperuserRequiredMixin, UpdateView):
    model = Ebook
    form_class = EbookForm
    template_name = "Product/manage_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    extra_context = {
        "page_title": "Editar ebook",
        "submit_label": "Salvar alterações",
    }
    success_url = reverse_lazy("product:manage")


class EbookDeleteView(SuperuserRequiredMixin, DeleteView):
    model = Ebook
    template_name = "Product/manage_confirm_delete.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    context_object_name = "ebook"
    success_url = reverse_lazy("product:manage")


class EbookListView(ListView):
    model = Ebook
    template_name = "Product/catalog.html"
    context_object_name = "ebooks"
    paginate_by = 12

    def get_queryset(self):
        queryset = Ebook.objects.filter(is_active=True)
        category = self.request.GET.get("categoria", "")
        valid_categories = {choice[0] for choice in Ebook.Category.choices}
        self.selected_category = category if category in valid_categories else ""

        if self.selected_category:
            queryset = queryset.filter(category=self.selected_category)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Ebook.Category.choices
        context["selected_category"] = self.selected_category
        return context


class EbookDetailView(DetailView):
    model = Ebook
    template_name = "Product/detail.html"
    context_object_name = "ebook"

    def get_queryset(self):
        return Ebook.objects.filter(is_active=True)
