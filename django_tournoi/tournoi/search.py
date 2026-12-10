"""Search teams and players with Elasticsearch, with a database fallback.

The database is the source of truth. Elasticsearch is a search index kept in
sync by signals; if it is disabled or unreachable, search degrades gracefully
to SQL queries instead of failing.
"""
import logging

from django.conf import settings
from django.db.models import Q
from django_elasticsearch_dsl.signals import RealTimeSignalProcessor
from elastic_transport import TransportError
from elasticsearch import ApiError
from elasticsearch_dsl import Q as ESQ

from .models import Equipe, Joueur

logger = logging.getLogger(__name__)

ES_ERRORS = (TransportError, ApiError)
MOTEUR_ES = "elasticsearch"
MOTEUR_DB = "base de données"
TYPES = ("equipes", "joueurs")


class SafeRealTimeSignalProcessor(RealTimeSignalProcessor):
    """Index on save/delete, but never break a write if Elasticsearch is down.

    The index may then be stale; `python manage.py search_index --rebuild -f`
    rebuilds it from the database.
    """

    def _safe(self, handler, sender, instance, **kwargs):
        try:
            handler(sender, instance, **kwargs)
        except ES_ERRORS as exc:
            logger.warning("Elasticsearch indexing skipped for %r: %s", instance, exc)

    def handle_save(self, sender, instance, **kwargs):
        self._safe(super().handle_save, sender, instance, **kwargs)

    def handle_pre_delete(self, sender, instance, **kwargs):
        self._safe(super().handle_pre_delete, sender, instance, **kwargs)

    def handle_delete(self, sender, instance, **kwargs):
        self._safe(super().handle_delete, sender, instance, **kwargs)


def rechercher(q="", poste=None, types=TYPES, limite=20):
    """Return {"moteur": ..., "equipes": [Equipe], "joueurs": [Joueur]}.

    Teams are only searched when no `poste` filter is given (a team has no position).
    """
    q = (q or "").strip()
    chercher_equipes = "equipes" in types and not poste
    chercher_joueurs = "joueurs" in types
    if settings.ELASTICSEARCH_ENABLED:
        try:
            return _rechercher_es(q, poste, chercher_equipes, chercher_joueurs, limite)
        except ES_ERRORS as exc:
            logger.warning("Elasticsearch unavailable, falling back to database search: %s", exc)
    return _rechercher_db(q, poste, chercher_equipes, chercher_joueurs, limite)


# --- Elasticsearch ------------------------------------------------------------

def _texte(q, champs):
    """Full-text query: fuzzy match (typos) + search-as-you-type on names."""
    return ESQ(
        "bool",
        should=[
            ESQ("multi_match", query=q, fields=champs, fuzziness="AUTO"),
            ESQ("match", **{"nom.autocomplete": {"query": q, "boost": 2}}),
        ],
        minimum_should_match=1,
    )


def _rechercher_es(q, poste, chercher_equipes, chercher_joueurs, limite):
    from .documents import EquipeDocument, JoueurDocument  # import only when ES is used

    equipes, joueurs = [], []
    if chercher_equipes:
        search = EquipeDocument.search()
        if q:
            search = search.query(_texte(q, ["nom^3", "ville"]))
        equipes = list(search[:limite].to_queryset())
    if chercher_joueurs:
        search = JoueurDocument.search()
        if q:
            search = search.query(_texte(q, ["nom^3", "poste_display", "equipe.nom"]))
        if poste:
            search = search.filter("term", poste=poste)
        joueurs = list(search[:limite].to_queryset().select_related("equipe"))
    return {"moteur": MOTEUR_ES, "equipes": equipes, "joueurs": joueurs}


# --- Database fallback --------------------------------------------------------

def _rechercher_db(q, poste, chercher_equipes, chercher_joueurs, limite):
    equipes, joueurs = [], []
    if chercher_equipes:
        qs = Equipe.objects.all()
        if q:
            qs = qs.filter(Q(nom__icontains=q) | Q(ville__icontains=q))
        equipes = list(qs[:limite])
    if chercher_joueurs:
        qs = Joueur.objects.select_related("equipe")
        if q:
            postes = [value for value, label in Joueur.Poste.choices if q.lower() in label.lower()]
            qs = qs.filter(Q(nom__icontains=q) | Q(equipe__nom__icontains=q) | Q(poste__in=postes))
        if poste:
            qs = qs.filter(poste=poste)
        joueurs = list(qs[:limite])
    return {"moteur": MOTEUR_DB, "equipes": equipes, "joueurs": joueurs}
