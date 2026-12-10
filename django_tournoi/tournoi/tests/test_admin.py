"""Admin writes must keep stored team statistics in sync."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tournoi.models import Equipe, Match
from tournoi.services import mettre_a_jour_stats


class AdminStatsSyncTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_superuser("admin", "admin@example.com", "pass")
        self.client.force_login(user)
        self.nice = Equipe.objects.create(nom="Nice", ville="Nice")
        self.monaco = Equipe.objects.create(nom="Monaco", ville="Monaco")
        self.lyon = Equipe.objects.create(nom="Lyon", ville="Lyon")

    def match_data(self, dom, ext, bd, be):
        return {"equipe_domicile": dom.pk, "equipe_exterieur": ext.pk, "buts_domicile": bd, "buts_exterieur": be}

    def test_add_and_change_match(self):
        self.client.post(reverse("admin:tournoi_match_add"), self.match_data(self.nice, self.monaco, 2, 0))
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 3)

        match = Match.objects.get()
        self.client.post(
            reverse("admin:tournoi_match_change", args=[match.pk]), self.match_data(self.nice, self.lyon, 2, 0)
        )
        self.monaco.refresh_from_db(); self.lyon.refresh_from_db()
        self.assertEqual((self.monaco.matchs_joues, self.lyon.matchs_joues), (0, 1))

    def make_match(self):
        match = Match.objects.create(
            equipe_domicile=self.nice, equipe_exterieur=self.monaco, buts_domicile=2, buts_exterieur=0
        )
        mettre_a_jour_stats(self.nice, self.monaco)
        return match

    def test_delete_match(self):
        match = self.make_match()
        self.client.post(reverse("admin:tournoi_match_delete", args=[match.pk]), {"post": "yes"})
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 0)

    def test_bulk_delete_matches(self):
        match = self.make_match()
        self.client.post(
            reverse("admin:tournoi_match_changelist"),
            {"action": "delete_selected", "_selected_action": [match.pk], "post": "yes"},
        )
        self.nice.refresh_from_db()
        self.assertEqual(self.nice.points, 0)

    def test_delete_equipe_recomputes_opponents(self):
        self.make_match()
        self.client.post(reverse("admin:tournoi_equipe_delete", args=[self.nice.pk]), {"post": "yes"})
        self.monaco.refresh_from_db()
        self.assertEqual(self.monaco.matchs_joues, 0)

    def test_bulk_delete_equipes_recomputes_opponents(self):
        self.make_match()
        self.client.post(
            reverse("admin:tournoi_equipe_changelist"),
            {"action": "delete_selected", "_selected_action": [self.nice.pk], "post": "yes"},
        )
        self.monaco.refresh_from_db()
        self.assertEqual(self.monaco.matchs_joues, 0)
