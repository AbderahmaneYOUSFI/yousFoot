from django.contrib import messages
from django.shortcuts import redirect, render
from rest_framework import viewsets

from .forms import EquipeForm, JoueurForm
from .models import Equipe, Joueur
from .serializers import EquipeSerializer, JoueurSerializer


# --- API (DRF) ---------------------------------------------------------------

class EquipeViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete teams."""

    queryset = Equipe.objects.all()
    serializer_class = EquipeSerializer


class JoueurViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete players."""

    queryset = Joueur.objects.all()
    serializer_class = JoueurSerializer


# --- Front-end (Django forms + Bootstrap) ------------------------------------

def _list_create_page(request, form_class, queryset, template, url_name, success_message):
    """Shared logic for pages that list objects and create one with a form."""
    if request.method == "POST":
        form = form_class(request.POST)
        if form.is_valid():
            obj = form.save()
            messages.success(request, success_message.format(obj=obj))
            return redirect(url_name)
    else:
        form = form_class()
    return render(request, template, {"form": form, "objects": queryset})


def equipes(request):
    """List teams and create a new one with a Django form."""
    return _list_create_page(
        request, EquipeForm, Equipe.objects.all(), "tournoi/equipes.html",
        "equipes", "L'équipe « {obj.nom} » a été créée.",
    )


def joueurs(request):
    """List players and create a new one (poste chosen from a dropdown)."""
    return _list_create_page(
        request, JoueurForm, Joueur.objects.all(), "tournoi/joueurs.html",
        "joueurs", "Le joueur « {obj.nom} » a été créé.",
    )
