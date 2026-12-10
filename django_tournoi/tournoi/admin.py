from django.contrib import admin

from . import services
from .models import Equipe, Joueur, Match


class JoueurInline(admin.TabularInline):
    model = Joueur
    extra = 0


@admin.register(Equipe)
class EquipeAdmin(admin.ModelAdmin):
    inlines = [JoueurInline]
    list_display = ["nom", "ville", "matchs_joues", "points", "buts_marques", "buts_encaisses"]
    readonly_fields = ["matchs_joues", "victoires", "nuls", "defaites", "buts_marques", "buts_encaisses", "points"]
    search_fields = ["nom", "ville"]

    def delete_model(self, request, obj):
        opponents = services.adversaires(obj)
        super().delete_model(request, obj)
        services.mettre_a_jour_stats(*opponents)

    def delete_queryset(self, request, queryset):
        opponents = set().union(*(services.adversaires(e) for e in queryset))
        super().delete_queryset(request, queryset)
        services.mettre_a_jour_stats(*opponents)


@admin.register(Joueur)
class JoueurAdmin(admin.ModelAdmin):
    list_display = ["nom", "poste", "equipe"]
    list_filter = ["poste", "equipe"]
    search_fields = ["nom"]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    """Admin writes also keep the stored team statistics in sync."""

    list_display = ["__str__", "equipe_domicile", "equipe_exterieur", "buts_domicile", "buts_exterieur"]
    list_select_related = ["equipe_domicile", "equipe_exterieur"]

    def save_model(self, request, obj, form, change):
        avant = []
        if change:
            ancien = Match.objects.get(pk=obj.pk)
            avant = [ancien.equipe_domicile_id, ancien.equipe_exterieur_id]
        super().save_model(request, obj, form, change)
        services.mettre_a_jour_stats(*avant, obj.equipe_domicile_id, obj.equipe_exterieur_id)

    def delete_model(self, request, obj):
        equipes = (obj.equipe_domicile_id, obj.equipe_exterieur_id)
        super().delete_model(request, obj)
        services.mettre_a_jour_stats(*equipes)

    def delete_queryset(self, request, queryset):
        equipes = set(queryset.values_list("equipe_domicile_id", flat=True)) | set(
            queryset.values_list("equipe_exterieur_id", flat=True)
        )
        super().delete_queryset(request, queryset)
        services.mettre_a_jour_stats(*equipes)
