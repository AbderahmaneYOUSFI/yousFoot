from django.contrib import admin

from .models import Equipe, Joueur


class JoueurInline(admin.TabularInline):
    model = Joueur
    extra = 0


@admin.register(Equipe)
class EquipeAdmin(admin.ModelAdmin):
    inlines = [JoueurInline]
    list_display = ["nom", "ville"]
    search_fields = ["nom", "ville"]


@admin.register(Joueur)
class JoueurAdmin(admin.ModelAdmin):
    list_display = ["nom", "poste", "equipe"]
    list_filter = ["poste", "equipe"]
    search_fields = ["nom"]
