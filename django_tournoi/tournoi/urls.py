from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("equipes", views.EquipeViewSet, basename="equipe")

urlpatterns = [
    path("", views.equipes, name="home"),
    path("equipes/", views.equipes, name="equipes"),
    path("api/", include(router.urls)),
]
