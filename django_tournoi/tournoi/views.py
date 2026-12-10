from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import filters, mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from . import search, services
from .forms import ChangerEquipeForm, EquipeForm, JoueurForm, MatchForm, RechercheForm, ScoreForm
from .models import Equipe, Joueur, Match
from .serializers import (
    ClassementSerializer,
    EquipeSerializer,
    JoueurFiltresSerializer,
    JoueurSerializer,
    MatchFiltresSerializer,
    MatchSerializer,
    RechercheParamsSerializer,
    RechercheResultatSerializer,
)


# --- API (DRF) ---------------------------------------------------------------

def _filtres(view, serializer_class):
    """Validate list filter query params (400 on invalid values)."""
    params = serializer_class(data=view.request.query_params)
    params.is_valid(raise_exception=True)
    return params.validated_data


class EquipeViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete teams."""

    queryset = Equipe.objects.avec_effectif()
    serializer_class = EquipeSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nom", "ville"]
    ordering_fields = ["nom", "ville", "points"]

    @extend_schema(responses=JoueurSerializer(many=True))
    @action(detail=True, methods=["get"])
    def joueurs(self, request, pk=None):
        """Custom route: GET /api/equipes/{id}/joueurs/ — the team's players."""
        equipe = self.get_object()
        serializer = JoueurSerializer(equipe.joueurs.all(), many=True)
        return Response(serializer.data)

    def perform_destroy(self, instance):
        # Deleting a team cascades to its matches: refresh the opponents' stats.
        opponents = services.adversaires(instance)
        instance.delete()
        services.mettre_a_jour_stats(*opponents)


@extend_schema_view(list=extend_schema(parameters=[JoueurFiltresSerializer]))
class JoueurViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete players.

    List filters: ?equipe=<id>, ?poste=<poste>, ?sans_equipe=true, ?search=, ?ordering=.
    """

    serializer_class = JoueurSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nom", "equipe__nom"]
    ordering_fields = ["nom", "poste"]

    def get_queryset(self):
        queryset = Joueur.objects.select_related("equipe")
        if self.action == "list":
            f = _filtres(self, JoueurFiltresSerializer)
            if "equipe" in f:
                queryset = queryset.filter(equipe_id=f["equipe"])
            if f.get("poste"):
                queryset = queryset.filter(poste=f["poste"])
            if f.get("sans_equipe") is not None:
                queryset = queryset.filter(equipe__isnull=f["sans_equipe"])
        return queryset


@extend_schema_view(list=extend_schema(parameters=[MatchFiltresSerializer]))
class MatchViewSet(viewsets.ModelViewSet):
    """Matches. Every write recomputes the stored stats of the teams involved.

    List filters: ?equipe=<id>, ?joue=true|false.
    """

    serializer_class = MatchSerializer

    def get_queryset(self):
        queryset = Match.objects.select_related("equipe_domicile", "equipe_exterieur")
        if self.action == "list":
            f = _filtres(self, MatchFiltresSerializer)
            if "equipe" in f:
                queryset = queryset.filter(Q(equipe_domicile_id=f["equipe"]) | Q(equipe_exterieur_id=f["equipe"]))
            if f.get("joue") is not None:
                queryset = queryset.filter(buts_domicile__isnull=not f["joue"])
        return queryset

    def perform_create(self, serializer):
        match = serializer.save()
        services.mettre_a_jour_stats(match.equipe_domicile, match.equipe_exterieur)

    def perform_update(self, serializer):
        avant = (serializer.instance.equipe_domicile_id, serializer.instance.equipe_exterieur_id)
        match = serializer.save()
        services.mettre_a_jour_stats(*avant, match.equipe_domicile, match.equipe_exterieur)

    def perform_destroy(self, instance):
        equipes = (instance.equipe_domicile_id, instance.equipe_exterieur_id)
        instance.delete()
        services.mettre_a_jour_stats(*equipes)

    @extend_schema(
        request=None,
        responses={201: inline_serializer("CalendrierGenere", {"matchs_crees": serializers.IntegerField()})},
    )
    @action(detail=False, methods=["post"], url_path="generer-calendrier")
    def generer_calendrier(self, request):
        """Custom route: POST /api/matchs/generer-calendrier/ — round-robin fixtures."""
        crees = services.generer_calendrier()
        return Response({"matchs_crees": crees}, status=status.HTTP_201_CREATED)


class ClassementViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """GET /api/classement/ — ranking by points, goal difference, goals scored."""

    serializer_class = ClassementSerializer
    pagination_class = None

    def get_queryset(self):
        return services.classement()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["rangs"] = {e.pk: rang for rang, e in enumerate(self.get_queryset(), start=1)}
        return context


@extend_schema(parameters=[RechercheParamsSerializer], responses=RechercheResultatSerializer)
class RechercheView(APIView):
    """GET /api/recherche/?q=&poste=&type= — search teams and players.

    Uses Elasticsearch (fuzzy, accent-insensitive, search-as-you-type) and falls
    back to database queries if it is unavailable; `moteur` tells which one ran.
    """

    def get(self, request):
        params = RechercheParamsSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        types = (data["type"],) if data.get("type") else search.TYPES
        resultats = search.rechercher(data["q"], poste=data.get("poste"), types=types)
        return Response(RechercheResultatSerializer({**resultats, "q": data["q"]}).data)


# --- Front-end (Django forms + Bootstrap) ------------------------------------

def _list_create_page(request, form_class, queryset, template, url_name, success_message, extra=None):
    """Shared logic for pages that list objects and create one with a form."""
    if request.method == "POST":
        form = form_class(request.POST)
        if form.is_valid():
            obj = form.save()
            messages.success(request, success_message.format(obj=obj))
            return redirect(url_name)
    else:
        form = form_class()
    context = {"form": form, "objects": queryset, **(extra or {})}
    return render(request, template, context)


def _flash_form_errors(request, form):
    # dict.fromkeys: same message on several fields is shown only once.
    for error in dict.fromkeys(e for errors in form.errors.values() for e in errors):
        messages.error(request, error)


def equipes(request):
    """List teams (with squad size) and create a new one with a Django form."""
    return _list_create_page(
        request, EquipeForm,
        Equipe.objects.avec_effectif(),
        "tournoi/equipes.html", "equipes", "L'équipe « {obj.nom} » a été créée.",
        extra={"max_joueurs": Equipe.MAX_JOUEURS},
    )


def joueurs(request):
    """List players and create a new one (poste and equipe from dropdowns)."""
    joueurs_qs = Joueur.objects.select_related("equipe")
    return _list_create_page(
        request, JoueurForm, joueurs_qs, "tournoi/joueurs.html",
        "joueurs", "Le joueur « {obj.nom} » a été créé.",
        extra={"lignes": [(j, ChangerEquipeForm(instance=j, auto_id=f"id_%s_{j.pk}")) for j in joueurs_qs]},
    )


@require_POST
def joueur_changer_equipe(request, pk):
    """Assign a player to a team (or none) from the per-player dropdown."""
    joueur = get_object_or_404(Joueur, pk=pk)
    form = ChangerEquipeForm(request.POST, instance=joueur)
    if form.is_valid():
        joueur = form.save()
        cible = joueur.equipe.nom if joueur.equipe else "aucune équipe"
        messages.success(request, f"{joueur.nom} → {cible}.")
    else:
        _flash_form_errors(request, form)
    return redirect("joueurs")


def matchs(request):
    """List matches, create one, and enter scores of unplayed fixtures."""
    if request.method == "POST":
        form = MatchForm(request.POST)
        if form.is_valid():
            match = form.save()
            services.mettre_a_jour_stats(match.equipe_domicile, match.equipe_exterieur)
            messages.success(request, f"Match enregistré : {match}.")
            return redirect("matchs")
    else:
        form = MatchForm()
    matchs_qs = Match.objects.select_related("equipe_domicile", "equipe_exterieur")
    lignes = [(m, ScoreForm(instance=m, auto_id=f"id_%s_{m.pk}")) for m in matchs_qs]
    return render(request, "tournoi/matchs.html", {"form": form, "lignes": lignes})


@require_POST
def match_score(request, pk):
    """Enter or correct the score of a match, then refresh both teams' stats."""
    match = get_object_or_404(Match, pk=pk)
    form = ScoreForm(request.POST, instance=match)
    if form.is_valid():
        match = form.save()
        services.mettre_a_jour_stats(match.equipe_domicile, match.equipe_exterieur)
        messages.success(request, f"Score enregistré : {match}.")
    else:
        _flash_form_errors(request, form)
    return redirect("matchs")


@require_POST
def match_supprimer(request, pk):
    match = get_object_or_404(Match, pk=pk)
    equipes_ids = (match.equipe_domicile_id, match.equipe_exterieur_id)
    match.delete()
    services.mettre_a_jour_stats(*equipes_ids)
    messages.success(request, "Match supprimé.")
    return redirect("matchs")


@require_POST
def matchs_generer(request):
    crees = services.generer_calendrier()
    if crees:
        messages.success(request, f"{crees} match(s) ajouté(s) au calendrier.")
    else:
        messages.info(request, "Le calendrier est déjà complet : chaque équipe affronte toutes les autres.")
    return redirect("matchs")


def classement(request):
    """Final ranking: points, then goal difference, then goals scored."""
    return render(request, "tournoi/classement.html", {"equipes": services.classement()})


def recherche(request):
    """Search page (server-rendered; live results via /api/recherche/ in JS)."""
    form = RechercheForm(request.GET or None)
    resultats, type_ = None, ""
    if form.is_valid():
        type_ = form.cleaned_data["type"]
        if form.cleaned_data["q"] or form.cleaned_data["poste"]:
            types = (type_,) if type_ else search.TYPES
            resultats = search.rechercher(form.cleaned_data["q"], poste=form.cleaned_data["poste"] or None, types=types)
    return render(request, "tournoi/recherche.html", {"form": form, "resultats": resultats, "type": type_})
