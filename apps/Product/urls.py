from django.urls import path
from django.shortcuts import render

app_name = "apps.Product"

urlpatterns = [
    path("", lambda request: render(request, "products/index.html"), name="list"),
]