"""Bonus: search teams and players (Elasticsearch, with database fallback)."""
import unittest
from unittest import mock

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from elastic_transport import ConnectionError as ESConnectionError
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi import search
from tournoi.models import Equipe, Joueur


def donnees():
    nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")
    psg = Equipe.objects.create(nom="Paris Saint-Germain", ville="Paris")
    Joueur.objects.create(nom="Kylian Mbappé", poste="attaquant", equipe=psg)
    Joueur.objects.create(nom="Gianluigi Donnarumma", poste="gardien", equipe=psg)
    Joueur.objects.create(nom="Dante", poste="defenseur", equipe=nice)
    Joueur.objects.create(nom="Marcin Bułka", poste="gardien", equipe=nice)
    return nice, psg


def noms(items):
    return [item["nom"] if isinstance(item, dict) else item.nom for item in items]


@override_settings(ELASTICSEARCH_ENABLED=False, ELASTICSEARCH_DSL_AUTOSYNC=False)
class RechercheDatabaseFallbackTests(APITestCase):
    def setUp(self):
        donnees()
        self.url = reverse("api-recherche")

    def test_route(self):
        self.assertEqual(self.url, "/api/recherche/")

    def test_search_by_player_name(self):
        data = self.client.get(self.url, {"q": "mbapp"}).data
        self.assertEqual(data["moteur"], search.MOTEUR_DB)
        self.assertEqual(noms(data["joueurs"]), ["Kylian Mbappé"])
        self.assertEqual(data["joueurs"][0]["equipe_nom"], "Paris Saint-Germain")

    def test_search_by_team_name_returns_team_and_its_players(self):
        data = self.client.get(self.url, {"q": "nice"}).data
        self.assertEqual(noms(data["equipes"]), ["OGC Nice"])
        self.assertEqual(sorted(noms(data["joueurs"])), ["Dante", "Marcin Bułka"])

    def test_search_by_poste_label(self):
        data = self.client.get(self.url, {"q": "gardien"}).data
        self.assertEqual(sorted(noms(data["joueurs"])), ["Gianluigi Donnarumma", "Marcin Bułka"])

    def test_filter_by_poste(self):
        data = self.client.get(self.url, {"poste": "gardien"}).data
        self.assertEqual(sorted(noms(data["joueurs"])), ["Gianluigi Donnarumma", "Marcin Bułka"])
        self.assertEqual(data["equipes"], [])  # teams have no position

    def test_query_and_poste_combined(self):
        data = self.client.get(self.url, {"q": "paris", "poste": "gardien"}).data
        self.assertEqual(noms(data["joueurs"]), ["Gianluigi Donnarumma"])

    def test_type_filter(self):
        data = self.client.get(self.url, {"q": "nice", "type": "equipes"}).data
        self.assertEqual(noms(data["equipes"]), ["OGC Nice"])
        self.assertEqual(data["joueurs"], [])

    def test_invalid_poste_returns_400(self):
        response = self.client.get(self.url, {"poste": "arbitre"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("poste", response.data)

    def test_invalid_type_returns_400(self):
        self.assertEqual(self.client.get(self.url, {"type": "matchs"}).status_code, status.HTTP_400_BAD_REQUEST)

    def test_too_long_query_returns_400(self):
        self.assertEqual(self.client.get(self.url, {"q": "x" * 101}).status_code, status.HTTP_400_BAD_REQUEST)


@override_settings(ELASTICSEARCH_ENABLED=True, ELASTICSEARCH_DSL_AUTOSYNC=False)
class RechercheElasticsearchDownTests(APITestCase):
    def test_falls_back_to_database_when_es_unreachable(self):
        donnees()
        with mock.patch.object(search, "_rechercher_es", side_effect=ESConnectionError("down")):
            response = self.client.get(reverse("api-recherche"), {"q": "dante"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["moteur"], search.MOTEUR_DB)
        self.assertEqual(noms(response.data["joueurs"]), ["Dante"])

    def test_write_succeeds_when_indexing_fails(self):
        """A save must not fail because Elasticsearch is down."""
        processor = search.SafeRealTimeSignalProcessor.__new__(search.SafeRealTimeSignalProcessor)
        equipe = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        with mock.patch(
            "django_elasticsearch_dsl.signals.RealTimeSignalProcessor.handle_save",
            side_effect=ESConnectionError("down"),
        ), self.assertLogs("tournoi.search", level="WARNING"):
            processor.handle_save(Equipe, equipe)  # does not raise


@override_settings(ELASTICSEARCH_ENABLED=False, ELASTICSEARCH_DSL_AUTOSYNC=False)
class RecherchePageTests(TestCase):
    def test_page_without_query(self):
        response = self.client.get(reverse("recherche"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tournoi/recherche.html")
        self.assertIsNone(response.context["resultats"])

    def test_page_with_query_renders_results(self):
        donnees()
        response = self.client.get(reverse("recherche"), {"q": "dante"})
        self.assertContains(response, "Dante")
        self.assertContains(response, search.MOTEUR_DB)

    def test_navbar_has_search_field(self):
        response = self.client.get(reverse("equipes"))
        self.assertContains(response, 'action="/recherche/"')


def elasticsearch_disponible():
    if not settings.ELASTICSEARCH_ENABLED:
        return False
    from elasticsearch_dsl.connections import connections

    try:
        return connections.get_connection().ping()
    except Exception:
        return False


@unittest.skipUnless(elasticsearch_disponible(), "Elasticsearch not available (run in Docker)")
class RechercheElasticsearchTests(APITestCase):
    """Integration tests against a real Elasticsearch (indices prefixed with test_)."""

    def setUp(self):
        from django_elasticsearch_dsl.registries import registry

        for index in registry.get_indices():
            index.delete(ignore=404)
            index.create()
        self.nice, self.psg = donnees()  # indexed by the signal processor
        self.url = reverse("api-recherche")

    def get(self, **params):
        data = self.client.get(self.url, params).data
        self.assertEqual(data["moteur"], search.MOTEUR_ES)
        return data

    def test_accent_insensitive(self):
        self.assertEqual(noms(self.get(q="mbappe")["joueurs"]), ["Kylian Mbappé"])
        self.assertIn("Marcin Bułka", noms(self.get(q="bulka")["joueurs"]))

    def test_typo_tolerant(self):
        self.assertIn("Kylian Mbappé", noms(self.get(q="mbape")["joueurs"]))
        self.assertIn("Gianluigi Donnarumma", noms(self.get(q="donaruma")["joueurs"]))

    def test_search_as_you_type(self):
        self.assertIn("OGC Nice", noms(self.get(q="ni")["equipes"]))
        self.assertIn("Paris Saint-Germain", noms(self.get(q="pari")["equipes"]))

    def test_search_by_poste_and_team(self):
        self.assertEqual(sorted(noms(self.get(q="gardien")["joueurs"])), ["Gianluigi Donnarumma", "Marcin Bułka"])
        self.assertIn("Dante", noms(self.get(q="nice")["joueurs"]))

    def test_filter_by_poste(self):
        data = self.get(q="paris", poste="gardien")
        self.assertEqual(noms(data["joueurs"]), ["Gianluigi Donnarumma"])

    def test_index_follows_writes(self):
        joueur = Joueur.objects.create(nom="Jean-Clair Todibo", poste="defenseur", equipe=self.nice)
        self.assertIn("Jean-Clair Todibo", noms(self.get(q="todibo")["joueurs"]))
        joueur.delete()
        self.assertEqual(self.get(q="todibo")["joueurs"], [])

    def test_team_rename_reindexes_players(self):
        self.nice.nom = "Gym Niçois"
        self.nice.save()
        self.assertIn("Dante", noms(self.get(q="gym")["joueurs"]))

    def test_team_delete_clears_team_on_indexed_players(self):
        self.nice.delete()  # players are freed (SET_NULL)
        data = self.get(q="dante")
        self.assertEqual(noms(data["joueurs"]), ["Dante"])
        self.assertIsNone(data["joueurs"][0]["equipe_nom"])
        self.assertEqual(self.get(q="nice")["equipes"], [])


@override_settings(ELASTICSEARCH_ENABLED=False, ELASTICSEARCH_DSL_AUTOSYNC=False)
class RechercheTypeSelectorPageTests(TestCase):
    def setUp(self):
        donnees()

    def test_page_has_type_selector(self):
        response = self.client.get(reverse("recherche"))
        self.assertContains(response, '<select name="type"')
        for label in ("Tout", "Équipes", "Joueurs"):
            self.assertContains(response, label)

    def test_type_equipes_only_shows_teams(self):
        response = self.client.get(reverse("recherche"), {"q": "nice", "type": "equipes"})
        resultats = response.context["resultats"]
        self.assertEqual(noms(resultats["equipes"]), ["OGC Nice"])
        self.assertEqual(resultats["joueurs"], [])
        self.assertContains(response, 'id="card-joueurs" class="col-lg-7 d-none"')

    def test_type_joueurs_only_shows_players(self):
        response = self.client.get(reverse("recherche"), {"q": "nice", "type": "joueurs"})
        resultats = response.context["resultats"]
        self.assertEqual(resultats["equipes"], [])
        self.assertEqual(sorted(noms(resultats["joueurs"])), ["Dante", "Marcin Bułka"])
        self.assertContains(response, 'id="card-equipes" class="col-lg-5 d-none"')

    def test_type_tout_shows_both(self):
        response = self.client.get(reverse("recherche"), {"q": "nice"})
        self.assertContains(response, 'id="card-equipes" class="col-lg-5"')
        self.assertContains(response, 'id="card-joueurs" class="col-lg-7"')

    def test_invalid_type_is_rejected_by_form(self):
        response = self.client.get(reverse("recherche"), {"q": "nice", "type": "matchs"})
        self.assertIsNone(response.context["resultats"])
        self.assertTrue(response.context["form"].errors)
