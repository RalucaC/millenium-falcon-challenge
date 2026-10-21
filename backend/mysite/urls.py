from django.http import HttpResponse
from django.urls import include, path

urlpatterns = [
    path("", lambda request: HttpResponse("Hello World")),
    # Every API route lives under /api/, so the frontend proxies exactly that prefix.
    path("api/", include("odds.urls")),
]
