from django.urls import path
from .views import (
    EbookCreateView,
    EbookDeleteView,
    EbookDetailView,
    EbookListView,
    EbookManageListView,
    EbookUpdateView,
)

app_name = "product"

urlpatterns = [
    path("", EbookListView.as_view(), name="list"),
    path("gerenciar/", EbookManageListView.as_view(), name="manage"),
    path("gerenciar/novo/", EbookCreateView.as_view(), name="create"),
    path("gerenciar/<slug:slug>/editar/", EbookUpdateView.as_view(), name="update"),
    path("gerenciar/<slug:slug>/excluir/", EbookDeleteView.as_view(), name="delete"),
    path("<slug:slug>/", EbookDetailView.as_view(), name="detail"),
]