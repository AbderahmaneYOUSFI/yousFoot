"""Step 4: Joueur <-> Equipe through the API, end-to-end scenarios."""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.models import Equipe, Joueur


class JoueurEquipeApiTests(APITestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        self.monaco = Equipe.objects.create(nom="AS Monaco", ville="Monaco")
        self.joueur = Joueur.objects.create(nom="Dante", poste="defenseur", equipe=self.nice)

    def test_retrieve_joueur_shows_equipe(self):
        response = self.client.get(reverse("joueur-detail", args=[self.joueur.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["equipe"], self.nice.pk)
        self.assertEqual(response.data["equipe_nom"], "OGC Nice")

    def test_patch_transfers_joueur(self):
        response = self.client.patch(
            reverse("joueur-detail", args=[self.joueur.pk]), {"equipe": self.monaco.pk}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.joueur.refresh_from_db()
        self.assertEqual(self.joueur.equipe, self.monaco)

    def test_patch_equipe_null_frees_joueur(self):
        response = self.client.patch(
            reverse("joueur-detail", args=[self.joueur.pk]), {"equipe": None}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.joueur.refresh_from_db()
        self.assertIsNone(self.joueur.equipe)

    def test_unknown_equipe_returns_400(self):
        response = self.client.post(
            reverse("joueur-list"), {"nom": "X", "poste": "milieu", "equipe": 999}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("equipe", response.data)

    def test_delete_equipe_via_api_frees_joueurs(self):
        response = self.client.delete(reverse("equipe-detail", args=[self.nice.pk]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.joueur.refresh_from_db()
        self.assertIsNone(self.joueur.equipe)

    def test_custom_action_unknown_equipe_404(self):
        response = self.client.get(reverse("equipe-joueurs", args=[999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class LimiteScenarioTests(APITestCase):
    """Full scenario: fill a team, 12th refused, free a spot, 12th accepted."""

    def test_full_squad_scenario(self):
        url = reverse("joueur-list")
        response = self.client.post(reverse("equipe-list"), {"nom": "OGC Nice", "ville": "Nice"}, format="json")
        equipe_id = response.data["id"]

        ids = []
        for i in range(Equipe.MAX_JOUEURS):
            response = self.client.post(url, {"nom": f"J{i}", "poste": "milieu", "equipe": equipe_id}, format="json")
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
            ids.append(response.data["id"])

        douzieme = {"nom": "Le 12e", "poste": "attaquant", "equipe": equipe_id}
        self.assertEqual(self.client.post(url, douzieme, format="json").status_code, status.HTTP_400_BAD_REQUEST)
        detail = self.client.get(reverse("equipe-detail", args=[equipe_id])).data
        self.assertEqual(detail["nb_joueurs"], 11)

        # Free one spot, then the 12th player fits.
        self.client.patch(reverse("joueur-detail", args=[ids[0]]), {"equipe": None}, format="json")
        self.assertEqual(self.client.post(url, douzieme, format="json").status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(self.client.get(reverse("equipe-joueurs", args=[equipe_id])).data), 11)

    def test_put_on_player_of_full_team_allowed(self):
        """Full update of a player already in a full team is not counted twice."""
        equipe = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        joueurs = [Joueur.objects.create(nom=f"J{i}", poste="milieu", equipe=equipe) for i in range(11)]
        response = self.client.put(
            reverse("joueur-detail", args=[joueurs[0].pk]),
            {"nom": "Renamed", "poste": "gardien", "equipe": equipe.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)


class PaginationOrderingTests(APITestCase):
    def test_equipes_api_is_ordered_by_nom(self):
        import warnings

        from django.core.paginator import UnorderedObjectListWarning

        for nom in ["Zebra FC", "Alpha FC", "Milan FC"]:
            Equipe.objects.create(nom=nom, ville="X")
        with warnings.catch_warnings():
            warnings.simplefilter("error", UnorderedObjectListWarning)
            response = self.client.get(reverse("equipe-list"))
        self.assertEqual([e["nom"] for e in response.data["results"]], ["Alpha FC", "Milan FC", "Zebra FC"])
