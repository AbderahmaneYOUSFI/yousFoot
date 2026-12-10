from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("equipes", views.EquipeViewSet, basename="equipe")
router.register("joueurs", views.JoueurViewSet, basename="joueur")

urlpatterns = [
    path("", views.equipes, name="home"),
    path("equipes/", views.equipes, name="equipes"),
    path("joueurs/", views.joueurs, name="joueurs"),
    path("joueurs/<int:pk>/equipe/", views.joueur_changer_equipe, name="joueur-changer-equipe"),
    path("api/", include(router.urls)),
]
