from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("equipes", views.EquipeViewSet, basename="equipe")
router.register("joueurs", views.JoueurViewSet, basename="joueur")
router.register("matchs", views.MatchViewSet, basename="match")
router.register("classement", views.ClassementViewSet, basename="classement")

urlpatterns = [
    path("", views.equipes, name="home"),
    path("equipes/", views.equipes, name="equipes"),
    path("joueurs/", views.joueurs, name="joueurs"),
    path("joueurs/<int:pk>/equipe/", views.joueur_changer_equipe, name="joueur-changer-equipe"),
    path("matchs/", views.matchs, name="matchs"),
    path("matchs/generer/", views.matchs_generer, name="matchs-generer"),
    path("matchs/<int:pk>/score/", views.match_score, name="match-score"),
    path("matchs/<int:pk>/supprimer/", views.match_supprimer, name="match-supprimer"),
    path("classement/", views.classement, name="classement"),
    path("recherche/", views.recherche, name="recherche"),
    path("api/recherche/", views.RechercheView.as_view(), name="api-recherche"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/", include(router.urls)),
]
