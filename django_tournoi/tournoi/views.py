from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .forms import ChangerEquipeForm, EquipeForm, JoueurForm
from .models import Equipe, Joueur
from .serializers import EquipeSerializer, JoueurSerializer


# --- API (DRF) ---------------------------------------------------------------

class EquipeViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete teams."""

    queryset = Equipe.objects.avec_effectif()
    serializer_class = EquipeSerializer

    @action(detail=True, methods=["get"])
    def joueurs(self, request, pk=None):
        """Custom route: GET /api/equipes/{id}/joueurs/ — the team's players."""
        equipe = self.get_object()
        serializer = JoueurSerializer(equipe.joueurs.all(), many=True)
        return Response(serializer.data)


class JoueurViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete players."""

    queryset = Joueur.objects.select_related("equipe")
    serializer_class = JoueurSerializer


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
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("joueurs")
