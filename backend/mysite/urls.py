from django.urls import include, path, re_path

from common.errors import not_found

urlpatterns = [
    # Every API route lives under /api/, so the frontend proxies exactly that prefix.
    path("api/", include("odds.urls")),
    
    # Last: every other URL (e.g. /api/odds/) gets the JSON 404 body, even with DEBUG on.
    re_path(r"", not_found),
]

# JSON bodies for errors raised outside the DRF views (used when DEBUG is off).
handler400 = "common.errors.bad_request"
handler500 = "common.errors.server_error"
