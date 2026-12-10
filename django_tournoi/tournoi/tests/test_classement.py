"""Step 5: ranking sorted by points, then goal difference, then goals scored."""
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from tournoi.models import Equipe, Match
from tournoi.services import classement, mettre_a_jour_stats


def tournoi_exemple():
    """Expected table: A 4 pts (5 scored), B 4 pts (3 scored), C 3 pts, D 0 pts."""
    a, b, c, d = (Equipe.objects.create(nom=n, ville=n) for n in "ABCD")
    for dom, ext, bd, be in [
        (a, b, 1, 1),  # draw: A +1, B +1
        (a, c, 0, 1),  # C wins: C +3
        (a, d, 4, 0),  # A wins: A +3 -> A = 4 pts, 5 scored, 2 conceded
        (b, d, 2, 0),  # B wins: B +3 -> B = 4 pts, 3 scored
    ]:
        Match.objects.create(equipe_domicile=dom, equipe_exterieur=ext, buts_domicile=bd, buts_exterieur=be)
    mettre_a_jour_stats(a, b, c, d)
    return a, b, c, d


def jouer(*scores):
    """Create teams by name and played matches, then refresh stats."""
    noms = {n for dom, ext, _, _ in scores for n in (dom, ext)}
    teams = {n: Equipe.objects.create(nom=n, ville=n) for n in sorted(noms)}
    for dom, ext, bd, be in scores:
        Match.objects.create(
            equipe_domicile=teams[dom], equipe_exterieur=teams[ext], buts_domicile=bd, buts_exterieur=be
        )
    mettre_a_jour_stats(*teams.values())
    return [e.nom for e in classement()]


class ClassementServiceTests(TestCase):
    def test_sorted_by_points(self):
        tournoi_exemple()
        self.assertEqual([e.nom for e in classement()], ["A", "B", "C", "D"])

    def test_tie_on_points_broken_by_goal_difference(self):
        # X: 3 pts, diff +1, 1 scored | Y: 3 pts, diff 0, 4 scored -> X ahead
        # (with "goals scored" as first tie-breaker, Y would be ahead).
        rang = jouer(("X", "W", 1, 0), ("Y", "W", 4, 3), ("Z", "Y", 1, 0))
        self.assertLess(rang.index("X"), rang.index("Y"))

    def test_tie_on_points_and_difference_broken_by_goals_scored(self):
        # X: 3 pts, diff +1, 1 scored | Y: 3 pts, diff +1, 4 scored -> Y ahead
        rang = jouer(("X", "Z", 1, 0), ("Y", "W", 4, 3))
        self.assertLess(rang.index("Y"), rang.index("X"))

    def test_full_tie_ordered_by_name(self):
        rang = jouer(("B", "D", 1, 0), ("A", "C", 1, 0))
        self.assertEqual(rang[:2], ["A", "B"])


class ClassementApiTests(APITestCase):
    def test_route(self):
        self.assertEqual(reverse("classement-list"), "/api/classement/")

    def test_api_returns_ranked_teams_with_stats(self):
        tournoi_exemple()
        data = self.client.get(reverse("classement-list")).data
        self.assertEqual([row["nom"] for row in data], ["A", "B", "C", "D"])
        self.assertEqual([row["rang"] for row in data], [1, 2, 3, 4])
        self.assertEqual(
            {k: data[0][k] for k in ("points", "buts_marques", "buts_encaisses")},
            {"points": 4, "buts_marques": 5, "buts_encaisses": 2},
        )


class ClassementPageTests(TestCase):
    def test_page_displays_ranking(self):
        tournoi_exemple()
        response = self.client.get(reverse("classement"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tournoi/classement.html")
        noms = [e.nom for e in response.context["equipes"]]
        self.assertEqual(noms, ["A", "B", "C", "D"])
        self.assertContains(response, "<td class=\"fw-bold\">4</td>", html=False)
