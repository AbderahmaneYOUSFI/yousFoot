"""Tournament business logic: points, statistics, fixtures and ranking.

Called from the DRF serializers/viewsets and the front-end views.
"""
from itertools import combinations

from django.db import transaction
from django.db.models import ExpressionWrapper, F, IntegerField, Q

from .models import Equipe, Match

POINTS_VICTOIRE = 3
POINTS_NUL = 1
POINTS_DEFAITE = 0


def points_match(buts_pour, buts_contre):
    """Points earned by a team for one match: 3 win, 1 draw, 0 loss."""
    if buts_pour > buts_contre:
        return POINTS_VICTOIRE
    if buts_pour == buts_contre:
        return POINTS_NUL
    return POINTS_DEFAITE


def calculer_stats(equipe):
    """Compute a team's statistics from its played matches."""
    stats = dict(matchs_joues=0, victoires=0, nuls=0, defaites=0, buts_marques=0, buts_encaisses=0, points=0)
    matchs = Match.objects.filter(
        Q(equipe_domicile=equipe) | Q(equipe_exterieur=equipe),
        buts_domicile__isnull=False,
        buts_exterieur__isnull=False,
    )
    for match in matchs:
        domicile = match.equipe_domicile_id == equipe.pk
        pour = match.buts_domicile if domicile else match.buts_exterieur
        contre = match.buts_exterieur if domicile else match.buts_domicile
        points = points_match(pour, contre)
        stats["matchs_joues"] += 1
        stats["buts_marques"] += pour
        stats["buts_encaisses"] += contre
        stats["points"] += points
        key = {POINTS_VICTOIRE: "victoires", POINTS_NUL: "nuls", POINTS_DEFAITE: "defaites"}[points]
        stats[key] += 1
    return stats


def mettre_a_jour_stats(*equipes):
    """Recompute and store the statistics of the given teams.

    Full recomputation (not incremental +/-) keeps the stored values correct
    after any create, update or delete of a match. Deleted teams are skipped.
    """
    ids = {e.pk if isinstance(e, Equipe) else e for e in equipes if e is not None}
    with transaction.atomic():
        for equipe in Equipe.objects.filter(pk__in=ids):
            Equipe.objects.filter(pk=equipe.pk).update(**calculer_stats(equipe))


def adversaires(equipe):
    """Ids of the teams that played (or will play) against `equipe`."""
    matchs = Match.objects.filter(Q(equipe_domicile=equipe) | Q(equipe_exterieur=equipe))
    return {m.equipe_exterieur_id if m.equipe_domicile_id == equipe.pk else m.equipe_domicile_id for m in matchs}


def generer_calendrier():
    """Create the missing fixtures so every team meets every other exactly once.

    Existing matches (played or not) are kept. Returns the number created.
    """
    existantes = {
        frozenset(p) for p in Match.objects.values_list("equipe_domicile_id", "equipe_exterieur_id")
    }
    ids = list(Equipe.objects.order_by("nom").values_list("pk", flat=True))
    nouveaux = [
        Match(equipe_domicile_id=dom, equipe_exterieur_id=ext)
        for dom, ext in combinations(ids, 2)
        if frozenset((dom, ext)) not in existantes
    ]
    Match.objects.bulk_create(nouveaux)
    return len(nouveaux)


def classement():
    """Teams ranked by points, then goal difference, then goals scored.

    Name is a last, deterministic tie-breaker. Goal difference is computed in
    SQL so the whole ranking is a single ordered query.
    """
    return Equipe.objects.annotate(
        diff_buts=ExpressionWrapper(F("buts_marques") - F("buts_encaisses"), output_field=IntegerField())
    ).order_by("-points", "-diff_buts", "-buts_marques", "nom")
