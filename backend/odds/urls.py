from django.urls import path

from .views import OddsView

urlpatterns = [
    path("odds", OddsView.as_view()),
]
