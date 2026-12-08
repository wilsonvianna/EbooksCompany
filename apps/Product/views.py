from django.views.generic import DetailView, ListView

from .models import Ebook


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
