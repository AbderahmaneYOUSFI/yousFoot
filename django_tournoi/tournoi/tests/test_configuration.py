"""Step 4: routing, admin and serializer configuration."""
from django.contrib import admin
from django.test import TestCase
from django.urls import resolve, reverse

from tournoi import views
from tournoi.models import Equipe, Joueur
from tournoi.serializers import EquipeSerializer, JoueurSerializer


class RoutingTests(TestCase):
    def test_front_routes_resolve_to_views(self):
        self.assertEqual(resolve("/").func, views.equipes)
        self.assertEqual(resolve("/equipes/").func, views.equipes)
        self.assertEqual(resolve("/joueurs/").func, views.joueurs)
        self.assertEqual(resolve("/joueurs/1/equipe/").func, views.joueur_changer_equipe)

    def test_api_routes_resolve_to_viewsets(self):
        self.assertEqual(resolve("/api/equipes/").func.cls, views.EquipeViewSet)
        self.assertEqual(resolve("/api/equipes/1/").func.cls, views.EquipeViewSet)
        self.assertEqual(resolve("/api/equipes/1/joueurs/").func.cls, views.EquipeViewSet)
        self.assertEqual(resolve("/api/joueurs/").func.cls, views.JoueurViewSet)
        self.assertEqual(resolve("/api/joueurs/1/").func.cls, views.JoueurViewSet)

    def test_api_root_lists_endpoints(self):
        response = self.client.get("/api/", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("equipes", response.json())
        self.assertIn("joueurs", response.json())

    def test_pages_respond(self):
        for url in ["/", reverse("equipes"), reverse("joueurs")]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_changer_equipe_rejects_get(self):
        joueur = Joueur.objects.create(nom="X", poste="milieu")
        response = self.client.get(reverse("joueur-changer-equipe", args=[joueur.pk]))
        self.assertEqual(response.status_code, 405)

    def test_changer_equipe_unknown_joueur_404(self):
        response = self.client.post(reverse("joueur-changer-equipe", args=[999]), {"equipe": ""})
        self.assertEqual(response.status_code, 404)


class AdminTests(TestCase):
    def test_models_registered_in_admin(self):
        self.assertIn(Equipe, admin.site._registry)
        self.assertIn(Joueur, admin.site._registry)


class SerializerConfigurationTests(TestCase):
    def test_equipe_serializer_fields(self):
        self.assertEqual(
            set(EquipeSerializer().fields),
            {
                "id", "nom", "ville", "nb_joueurs", "matchs_joues", "victoires", "nuls", "defaites",
                "buts_marques", "buts_encaisses", "difference_buts", "points",
            },
        )

    def test_joueur_serializer_fields(self):
        self.assertEqual(
            set(JoueurSerializer().fields),
            {"id", "nom", "poste", "poste_display", "equipe", "equipe_nom"},
        )

    def test_read_only_fields_are_ignored_on_write(self):
        serializer = EquipeSerializer(data={"nom": "OGC Nice", "ville": "Nice", "nb_joueurs": 99})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        equipe = serializer.save()
        self.assertEqual(EquipeSerializer(equipe).data["nb_joueurs"], 0)

    def test_joueur_without_equipe_serializes_null(self):
        data = JoueurSerializer(Joueur.objects.create(nom="Libre", poste="milieu")).data
        self.assertIsNone(data["equipe"])
        self.assertIsNone(data["equipe_nom"])
