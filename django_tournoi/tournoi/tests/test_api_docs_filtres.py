"""Bonus: API documentation (OpenAPI/Swagger) and API filters."""
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.models import Equipe, Joueur, Match


class ApiDocumentationTests(TestCase):
    def test_schema_is_generated(self):
        response = self.client.get(reverse("schema"), HTTP_ACCEPT="application/vnd.oai.openapi+json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema["info"]["title"], "yousFoot — API du tournoi")
        for path in [
            "/api/equipes/", "/api/equipes/{id}/joueurs/", "/api/joueurs/", "/api/matchs/",
            "/api/matchs/generer-calendrier/", "/api/classement/", "/api/recherche/",
        ]:
            self.assertIn(path, schema["paths"])

    def test_search_parameters_documented(self):
        schema = self.client.get(reverse("schema"), HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
        params = {p["name"] for p in schema["paths"]["/api/recherche/"]["get"]["parameters"]}
        self.assertTrue({"q", "poste", "type"} <= params)

    def test_filter_parameters_documented(self):
        schema = self.client.get(reverse("schema"), HTTP_ACCEPT="application/vnd.oai.openapi+json").json()
        params = {p["name"] for p in schema["paths"]["/api/joueurs/"]["get"]["parameters"]}
        self.assertTrue({"equipe", "poste", "sans_equipe", "search", "ordering"} <= params)

    def test_swagger_and_redoc_pages(self):
        self.assertEqual(reverse("swagger-ui"), "/api/docs/")
        self.assertEqual(self.client.get(reverse("swagger-ui")).status_code, 200)
        self.assertEqual(self.client.get(reverse("redoc")).status_code, 200)

    def test_navbar_links_to_docs(self):
        self.assertContains(self.client.get(reverse("equipes")), 'href="/api/docs/"')


class ApiFiltresTests(APITestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        self.monaco = Equipe.objects.create(nom="AS Monaco", ville="Monaco")
        self.lyon = Equipe.objects.create(nom="Olympique Lyonnais", ville="Lyon")
        Joueur.objects.create(nom="Dante", poste="defenseur", equipe=self.nice)
        Joueur.objects.create(nom="Marcin Bulka", poste="gardien", equipe=self.nice)
        Joueur.objects.create(nom="Philipp Köhn", poste="gardien", equipe=self.monaco)
        Joueur.objects.create(nom="Agent Libre", poste="milieu")
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=1, buts_exterieur=0)
        Match.objects.create(equipe_domicile=self.lyon, equipe_exterieur=self.nice)

    def noms(self, url, **params):
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return [r["nom"] for r in response.data["results"]]

    def test_joueurs_filter_by_equipe(self):
        self.assertEqual(self.noms(reverse("joueur-list"), equipe=self.nice.pk), ["Dante", "Marcin Bulka"])

    def test_joueurs_filter_by_poste(self):
        self.assertEqual(self.noms(reverse("joueur-list"), poste="gardien"), ["Marcin Bulka", "Philipp Köhn"])

    def test_joueurs_filters_combined(self):
        self.assertEqual(self.noms(reverse("joueur-list"), equipe=self.nice.pk, poste="gardien"), ["Marcin Bulka"])

    def test_joueurs_sans_equipe(self):
        self.assertEqual(self.noms(reverse("joueur-list"), sans_equipe="true"), ["Agent Libre"])

    def test_joueurs_search(self):
        self.assertEqual(self.noms(reverse("joueur-list"), search="monaco"), ["Philipp Köhn"])

    def test_joueurs_ordering(self):
        self.assertEqual(self.noms(reverse("joueur-list"), ordering="-nom")[0], "Philipp Köhn")

    def test_invalid_filter_values_return_400(self):
        url = reverse("joueur-list")
        for params in ({"poste": "arbitre"}, {"equipe": "abc"}, {"sans_equipe": "peut-etre"}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(url, params).status_code, status.HTTP_400_BAD_REQUEST)

    def test_equipes_search_and_ordering(self):
        self.assertEqual(self.noms(reverse("equipe-list"), search="lyon"), ["Olympique Lyonnais"])
        self.assertEqual(self.noms(reverse("equipe-list"), ordering="ville")[0], "Olympique Lyonnais")

    def test_matchs_filter_by_equipe_and_played(self):
        url = reverse("match-list")
        self.assertEqual(self.client.get(url, {"equipe": self.nice.pk}).data["count"], 2)
        self.assertEqual(self.client.get(url, {"equipe": self.monaco.pk}).data["count"], 1)
        joues = self.client.get(url, {"joue": "true"}).data["results"]
        self.assertEqual([m["equipe_domicile_nom"] for m in joues], ["OGC Nice"])
        self.assertEqual(self.client.get(url, {"joue": "false"}).data["count"], 1)
