from django.contrib import messages
from django.shortcuts import redirect, render
from rest_framework import viewsets

from .forms import EquipeForm
from .models import Equipe
from .serializers import EquipeSerializer


# --- API (DRF) ---------------------------------------------------------------

class EquipeViewSet(viewsets.ModelViewSet):
    """List, create, retrieve, update and delete teams."""

    queryset = Equipe.objects.all()
    serializer_class = EquipeSerializer


# --- Front-end (Django forms + Bootstrap) ------------------------------------

def equipes(request):
    """List teams and create a new one with a Django form."""
    if request.method == "POST":
        form = EquipeForm(request.POST)
        if form.is_valid():
            equipe = form.save()
            messages.success(request, f"L'équipe « {equipe.nom} » a été créée.")
            return redirect("equipes")
    else:
        form = EquipeForm()
    return render(
        request,
        "tournoi/equipes.html",
        {"form": form, "equipes": Equipe.objects.all()},
    )
