from django.http import HttpResponse
from django.urls import include, path

urlpatterns = [
    # Every API route lives under /api/, so the frontend proxies exactly that prefix.
    path("api/", include("odds.urls")),
]
