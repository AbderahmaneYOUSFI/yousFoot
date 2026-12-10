"""Step 5: matches, unique pairings, points and stored statistics."""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.models import Equipe, Match
from tournoi.services import generer_calendrier, mettre_a_jour_stats, points_match


def equipes(*noms):
    return [Equipe.objects.create(nom=nom, ville=nom) for nom in noms]


class PointsTests(TestCase):
    def test_points_rule(self):
        self.assertEqual(points_match(2, 1), 3)  # win
        self.assertEqual(points_match(1, 1), 1)  # draw
        self.assertEqual(points_match(0, 3), 0)  # loss


class MatchModelTests(TestCase):
    def setUp(self):
        self.nice, self.monaco, self.lyon = equipes("Nice", "Monaco", "Lyon")

    def test_create_match(self):
        match = Match.objects.create(
            equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=2, buts_exterieur=1
        )
        self.assertEqual(str(match), "Nice 2 - 1 Monaco")
        self.assertTrue(match.est_joue)

    def test_unplayed_match(self):
        match = Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        self.assertFalse(match.est_joue)
        self.assertEqual(str(match), "Nice - Monaco (à jouer)")

    def test_team_cannot_play_itself(self):
        with self.assertRaises(ValidationError):
            Match(equipe_domicile=self.nice, equipe_exterieur=self.nice).full_clean()

    def test_team_cannot_play_itself_db_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.nice)

    def test_pair_unique_same_order(self):
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        with self.assertRaises(ValidationError):
            Match(equipe_domicile=self.nice, equipe_exterieur=self.monaco).full_clean()

    def test_pair_unique_reversed_order(self):
        """A vs B and B vs A are the same pairing: only one match allowed."""
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        with self.assertRaises(ValidationError):
            Match(equipe_domicile=self.monaco, equipe_exterieur=self.nice).full_clean()

    def test_pair_unique_db_constraint(self):
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Match.objects.create(equipe_domicile=self.monaco, equipe_exterieur=self.nice)

    def test_scores_both_or_none(self):
        with self.assertRaises(ValidationError):
            Match(equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=1).full_clean()

    def test_negative_score_rejected(self):
        with self.assertRaises(ValidationError):
            Match(
                equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=-1, buts_exterieur=0
            ).full_clean()


class StatsTests(TestCase):
    def setUp(self):
        self.nice, self.monaco, self.lyon = equipes("Nice", "Monaco", "Lyon")

    def jouer(self, dom, ext, bd, be):
        match = Match.objects.create(equipe_domicile=dom, equipe_exterieur=ext, buts_domicile=bd, buts_exterieur=be)
        mettre_a_jour_stats(dom, ext)
        return match

    def test_win_loss_stats(self):
        self.jouer(self.nice, self.monaco, 3, 1)
        self.nice.refresh_from_db(); self.monaco.refresh_from_db()
        self.assertEqual(
            (self.nice.points, self.nice.buts_marques, self.nice.buts_encaisses, self.nice.victoires), (3, 3, 1, 1)
        )
        self.assertEqual(
            (self.monaco.points, self.monaco.buts_marques, self.monaco.buts_encaisses, self.monaco.defaites),
            (0, 1, 3, 1),
        )

    def test_draw_stats(self):
        self.jouer(self.nice, self.monaco, 2, 2)
        for equipe in (self.nice, self.monaco):
            equipe.refresh_from_db()
            self.assertEqual((equipe.points, equipe.nuls, equipe.matchs_joues), (1, 1, 1))

    def test_stats_accumulate_home_and_away(self):
        self.jouer(self.nice, self.monaco, 2, 0)   # Nice +3
        self.jouer(self.lyon, self.nice, 1, 1)     # Nice +1 (away)
        self.nice.refresh_from_db()
        self.assertEqual((self.nice.points, self.nice.buts_marques, self.nice.buts_encaisses), (4, 3, 1))
        self.assertEqual(self.nice.difference_buts, 2)
        self.assertEqual(self.nice.matchs_joues, 2)

    def test_unplayed_matches_ignored(self):
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        mettre_a_jour_stats(self.nice, self.monaco)
        self.nice.refresh_from_db()
        self.assertEqual((self.nice.points, self.nice.matchs_joues), (0, 0))


class CalendrierTests(TestCase):
    def test_generates_each_pair_exactly_once(self):
        teams = equipes("A", "B", "C", "D")
        crees = generer_calendrier()
        self.assertEqual(crees, 6)  # n(n-1)/2
        paires = {frozenset((m.equipe_domicile_id, m.equipe_exterieur_id)) for m in Match.objects.all()}
        self.assertEqual(len(paires), 6)
        for equipe in teams:
            adversaires = Match.objects.filter(equipe_domicile=equipe).count() + Match.objects.filter(
                equipe_exterieur=equipe
            ).count()
            self.assertEqual(adversaires, 3)

    def test_generation_is_idempotent_and_keeps_existing(self):
        a, b, c = equipes("A", "B", "C")
        Match.objects.create(equipe_domicile=b, equipe_exterieur=a, buts_domicile=1, buts_exterieur=0)
        self.assertEqual(generer_calendrier(), 2)
        self.assertEqual(generer_calendrier(), 0)
        self.assertEqual(Match.objects.count(), 3)
        self.assertTrue(Match.objects.get(equipe_domicile=b, equipe_exterieur=a).est_joue)


class MatchApiTests(APITestCase):
    def setUp(self):
        self.nice, self.monaco, self.lyon = equipes("Nice", "Monaco", "Lyon")
        self.url = reverse("match-list")

    def post(self, dom, ext, bd=None, be=None):
        return self.client.post(
            self.url,
            {"equipe_domicile": dom.pk, "equipe_exterieur": ext.pk, "buts_domicile": bd, "buts_exterieur": be},
            format="json",
        )

    def test_routes(self):
        self.assertEqual(self.url, "/api/matchs/")
        self.assertEqual(reverse("match-generer-calendrier"), "/api/matchs/generer-calendrier/")

    def test_create_match_updates_stats(self):
        response = self.post(self.nice, self.monaco, 2, 1)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["equipe_domicile_nom"], "Nice")
        self.nice.refresh_from_db(); self.monaco.refresh_from_db()
        self.assertEqual((self.nice.points, self.monaco.points), (3, 0))

    def test_duplicate_pair_returns_400(self):
        self.post(self.nice, self.monaco, 2, 1)
        response = self.post(self.monaco, self.nice, 0, 0)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Match.objects.count(), 1)

    def test_same_team_returns_400(self):
        response = self.post(self.nice, self.nice, 1, 0)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_score_recomputes_stats(self):
        match_id = self.post(self.nice, self.monaco, 2, 1).data["id"]
        response = self.client.patch(
            reverse("match-detail", args=[match_id]), {"buts_domicile": 0, "buts_exterieur": 1}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.nice.refresh_from_db(); self.monaco.refresh_from_db()
        self.assertEqual((self.nice.points, self.monaco.points), (0, 3))
        self.assertEqual((self.nice.buts_marques, self.nice.buts_encaisses), (0, 1))

    def test_changing_team_recomputes_old_and_new(self):
        match_id = self.post(self.nice, self.monaco, 2, 1).data["id"]
        self.client.patch(reverse("match-detail", args=[match_id]), {"equipe_exterieur": self.lyon.pk}, format="json")
        self.monaco.refresh_from_db(); self.lyon.refresh_from_db()
        self.assertEqual((self.monaco.matchs_joues, self.monaco.buts_marques), (0, 0))
        self.assertEqual((self.lyon.matchs_joues, self.lyon.buts_marques), (1, 1))

    def test_delete_match_recomputes_stats(self):
        match_id = self.post(self.nice, self.monaco, 2, 1).data["id"]
        self.client.delete(reverse("match-detail", args=[match_id]))
        self.nice.refresh_from_db()
        self.assertEqual((self.nice.points, self.nice.matchs_joues), (0, 0))

    def test_delete_equipe_recomputes_opponents(self):
        self.post(self.nice, self.monaco, 2, 1)
        self.client.delete(reverse("equipe-detail", args=[self.nice.pk]))
        self.monaco.refresh_from_db()
        self.assertEqual((self.monaco.matchs_joues, self.monaco.buts_encaisses), (0, 0))

    def test_generer_calendrier_action(self):
        response = self.client.post(reverse("match-generer-calendrier"))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["matchs_crees"], 3)

    def test_stats_exposed_on_equipe(self):
        self.post(self.nice, self.monaco, 2, 1)
        data = self.client.get(reverse("equipe-detail", args=[self.nice.pk])).data
        for key, value in {"points": 3, "buts_marques": 2, "buts_encaisses": 1, "difference_buts": 1}.items():
            self.assertEqual(data[key], value)

    def test_stats_are_read_only_in_api(self):
        response = self.client.patch(reverse("equipe-detail", args=[self.nice.pk]), {"points": 99}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 0)


class MatchFrontTests(TestCase):
    def setUp(self):
        self.nice, self.monaco, self.lyon = equipes("Nice", "Monaco", "Lyon")

    def test_routes(self):
        self.assertEqual(reverse("matchs"), "/matchs/")
        self.assertEqual(reverse("match-score", args=[1]), "/matchs/1/score/")
        self.assertEqual(reverse("classement"), "/classement/")

    def test_page_renders(self):
        response = self.client.get(reverse("matchs"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tournoi/matchs.html")
        self.assertContains(response, '<select name="equipe_domicile"')

    def test_create_match_via_form_updates_stats(self):
        response = self.client.post(
            reverse("matchs"),
            {"equipe_domicile": self.nice.pk, "equipe_exterieur": self.monaco.pk, "buts_domicile": 3, "buts_exterieur": 0},
        )
        self.assertRedirects(response, reverse("matchs"))
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 3)

    def test_duplicate_pair_shows_form_error(self):
        Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        response = self.client.post(
            reverse("matchs"), {"equipe_domicile": self.monaco.pk, "equipe_exterieur": self.nice.pk}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "déjà affrontées")
        self.assertEqual(Match.objects.count(), 1)

    def test_same_team_shows_form_error(self):
        response = self.client.post(
            reverse("matchs"), {"equipe_domicile": self.nice.pk, "equipe_exterieur": self.nice.pk}
        )
        self.assertContains(response, "contre elle-même")

    def test_enter_score_inline_updates_stats_and_display(self):
        match = Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        response = self.client.post(
            reverse("match-score", args=[match.pk]), {"buts_domicile": 1, "buts_exterieur": 2}, follow=True
        )
        self.assertContains(response, "Score enregistré : Nice 1 - 2 Monaco")
        self.monaco.refresh_from_db()
        self.assertEqual(self.monaco.points, 3)
        page = self.client.get(reverse("classement"))
        self.assertEqual(page.context["equipes"][0], self.monaco)

    def test_incomplete_score_rejected(self):
        match = Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        response = self.client.post(
            reverse("match-score", args=[match.pk]), {"buts_domicile": 1, "buts_exterieur": ""}, follow=True
        )
        self.assertContains(response, "Renseignez les deux scores")
        match.refresh_from_db()
        self.assertFalse(match.est_joue)

    def test_empty_score_rejected(self):
        """Submitting the score form with both fields empty must not claim success."""
        match = Match.objects.create(equipe_domicile=self.nice, equipe_exterieur=self.monaco)
        response = self.client.post(
            reverse("match-score", args=[match.pk]), {"buts_domicile": "", "buts_exterieur": ""}, follow=True
        )
        self.assertNotContains(response, "Score enregistré")
        self.assertContains(response, "Renseignez les deux scores", count=1)
        match.refresh_from_db()
        self.assertFalse(match.est_joue)

    def test_empty_score_does_not_erase_played_match(self):
        match = Match.objects.create(
            equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=2, buts_exterieur=1
        )
        mettre_a_jour_stats(self.nice, self.monaco)
        self.client.post(reverse("match-score", args=[match.pk]), {"buts_domicile": "", "buts_exterieur": ""})
        match.refresh_from_db()
        self.assertEqual((match.buts_domicile, match.buts_exterieur), (2, 1))
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 3)

    def test_generate_calendar_button(self):
        response = self.client.post(reverse("matchs-generer"), follow=True)
        self.assertContains(response, "3 match(s) ajouté(s)")
        response = self.client.post(reverse("matchs-generer"), follow=True)
        self.assertContains(response, "déjà complet")

    def test_delete_match_recomputes_stats(self):
        match = Match.objects.create(
            equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=2, buts_exterieur=0
        )
        mettre_a_jour_stats(self.nice, self.monaco)
        self.client.post(reverse("match-supprimer", args=[match.pk]))
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 0)
        self.assertFalse(Match.objects.exists())
