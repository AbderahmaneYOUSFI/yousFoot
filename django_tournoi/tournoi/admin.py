from django.contrib import admin

from .models import Equipe, Joueur


@admin.register(Equipe)
class EquipeAdmin(admin.ModelAdmin):
    list_display = ["nom", "ville"]
    search_fields = ["nom", "ville"]


@admin.register(Joueur)
class JoueurAdmin(admin.ModelAdmin):
    list_display = ["nom", "poste"]
    list_filter = ["poste"]
    search_fields = ["nom"]
