from django.urls import path
from .views import EbookDetailView, EbookListView

app_name = "product"

urlpatterns = [
    path("", EbookListView.as_view(), name="list"),
    path("<slug:slug>/", EbookDetailView.as_view(), name="detail"),
]