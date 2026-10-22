from django.urls import path

from .views import HealthView, OddsView

urlpatterns = [
    path("odds", OddsView.as_view()),
    path("healthz", HealthView.as_view()),
]
