"""Step 3: assigning players to a team, 11 players max per team."""
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.forms import JoueurForm
from tournoi.models import Equipe, Joueur


def remplir(equipe, n=Equipe.MAX_JOUEURS):
    """Create n players in the given team."""
    return [
        Joueur.objects.create(nom=f"Joueur {i}", poste=Joueur.Poste.MILIEU, equipe=equipe)
        for i in range(n)
    ]


class RelationTests(TestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")

    def test_joueur_linked_to_equipe(self):
        joueur = Joueur.objects.create(nom="Dante", poste="defenseur", equipe=self.nice)
        self.assertEqual(joueur.equipe, self.nice)
        self.assertEqual(list(self.nice.joueurs.all()), [joueur])

    def test_equipe_is_optional(self):
        joueur = Joueur.objects.create(nom="Agent libre", poste="milieu")
        joueur.full_clean()
        self.assertIsNone(joueur.equipe)

    def test_deleting_equipe_frees_its_joueurs(self):
        joueur = Joueur.objects.create(nom="Dante", poste="defenseur", equipe=self.nice)
        self.nice.delete()
        joueur.refresh_from_db()
        self.assertIsNone(joueur.equipe)


class LimiteJoueursModelTests(TestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")

    def test_max_is_11(self):
        self.assertEqual(Equipe.MAX_JOUEURS, 11)

    def test_eleven_players_allowed(self):
        remplir(self.nice)
        self.assertEqual(self.nice.joueurs.count(), 11)
        self.nice.full_clean()

    def test_twelfth_player_rejected_by_clean(self):
        remplir(self.nice)
        joueur = Joueur(nom="Le 12e", poste="attaquant", equipe=self.nice)
        with self.assertRaises(ValidationError) as ctx:
            joueur.full_clean()
        self.assertIn("equipe", ctx.exception.message_dict)

    def test_twelfth_player_rejected_on_save(self):
        """Even bypassing forms/serializers, the database never gets a 12th player."""
        remplir(self.nice)
        with self.assertRaises(ValidationError):
            Joueur.objects.create(nom="Le 12e", poste="attaquant", equipe=self.nice)
        self.assertEqual(self.nice.joueurs.count(), 11)

    def test_moving_player_into_full_team_rejected(self):
        remplir(self.nice)
        monaco = Equipe.objects.create(nom="AS Monaco", ville="Monaco")
        joueur = Joueur.objects.create(nom="Transfert", poste="milieu", equipe=monaco)
        joueur.equipe = self.nice
        with self.assertRaises(ValidationError):
            joueur.save()

    def test_updating_player_of_full_team_allowed(self):
        """A player already in a full team can still be edited (not counted twice)."""
        joueurs = remplir(self.nice)
        joueur = joueurs[0]
        joueur.nom = "Renamed"
        joueur.full_clean()
        joueur.save()

    def test_equipe_clean_detects_over_capacity(self):
        remplir(self.nice)
        # Force a 12th player at the DB level (bulk_create skips save()).
        Joueur.objects.bulk_create([Joueur(nom="Fraude", poste="milieu", equipe=self.nice)])
        with self.assertRaises(ValidationError):
            self.nice.full_clean()

    def test_places_restantes(self):
        remplir(self.nice, 4)
        self.assertEqual(self.nice.places_restantes, 7)
        self.assertFalse(self.nice.est_complete)
        remplir(self.nice, 7)
        self.assertTrue(self.nice.est_complete)


class AssignationApiTests(APITestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")

    def test_create_joueur_with_equipe(self):
        response = self.client.post(
            reverse("joueur-list"),
            {"nom": "Dante", "poste": "defenseur", "equipe": self.nice.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["equipe"], self.nice.pk)
        self.assertEqual(response.data["equipe_nom"], "OGC Nice")

    def test_create_twelfth_joueur_returns_400(self):
        remplir(self.nice)
        response = self.client.post(
            reverse("joueur-list"),
            {"nom": "Le 12e", "poste": "attaquant", "equipe": self.nice.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("equipe", response.data)
        self.assertEqual(self.nice.joueurs.count(), 11)

    def test_patch_joueur_into_full_team_returns_400(self):
        remplir(self.nice)
        joueur = Joueur.objects.create(nom="Libre", poste="milieu")
        response = self.client.patch(
            reverse("joueur-detail", args=[joueur.pk]), {"equipe": self.nice.pk}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_equipe_exposes_nb_joueurs(self):
        remplir(self.nice, 3)
        response = self.client.get(reverse("equipe-detail", args=[self.nice.pk]))
        self.assertEqual(response.data["nb_joueurs"], 3)

    def test_custom_action_lists_team_players(self):
        remplir(self.nice, 2)
        Joueur.objects.create(nom="Ailleurs", poste="milieu")
        response = self.client.get(reverse("equipe-joueurs", args=[self.nice.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(reverse("equipe-joueurs", args=[self.nice.pk]), f"/api/equipes/{self.nice.pk}/joueurs/")
        self.assertEqual(len(response.data), 2)


class AssignationFrontTests(TestCase):
    def setUp(self):
        self.nice = Equipe.objects.create(nom="OGC Nice", ville="Nice")

    def test_form_has_equipe_dropdown(self):
        form = JoueurForm()
        self.assertIn("equipe", form.fields)
        self.assertIn("OGC Nice", form.as_p())

    def test_form_rejects_twelfth_player(self):
        remplir(self.nice)
        form = JoueurForm(data={"nom": "Le 12e", "poste": "attaquant", "equipe": self.nice.pk})
        self.assertFalse(form.is_valid())
        self.assertIn("equipe", form.errors)

    def test_page_creates_joueur_in_equipe(self):
        self.client.post(reverse("joueurs"), {"nom": "Dante", "poste": "defenseur", "equipe": self.nice.pk})
        self.assertEqual(Joueur.objects.get(nom="Dante").equipe, self.nice)

    def test_change_equipe_per_player(self):
        joueur = Joueur.objects.create(nom="Libre", poste="milieu")
        response = self.client.post(
            reverse("joueur-changer-equipe", args=[joueur.pk]), {"equipe": self.nice.pk}
        )
        self.assertRedirects(response, reverse("joueurs"))
        joueur.refresh_from_db()
        self.assertEqual(joueur.equipe, self.nice)

    def test_change_equipe_to_full_team_shows_error(self):
        remplir(self.nice)
        joueur = Joueur.objects.create(nom="Libre", poste="milieu")
        response = self.client.post(
            reverse("joueur-changer-equipe", args=[joueur.pk]), {"equipe": self.nice.pk}, follow=True
        )
        joueur.refresh_from_db()
        self.assertIsNone(joueur.equipe)
        self.assertContains(response, "11 joueurs")

    def test_equipes_page_shows_effectif(self):
        remplir(self.nice, 4)
        response = self.client.get(reverse("equipes"))
        self.assertContains(response, "4/11")
