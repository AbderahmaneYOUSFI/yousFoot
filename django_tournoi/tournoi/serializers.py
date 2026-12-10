import copy

from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.settings import api_settings

from .models import Equipe, Joueur, Match


def django_to_drf_errors(exc):
    """Convert a Django ValidationError into a DRF ValidationError (400)."""
    errors = exc.message_dict
    if NON_FIELD_ERRORS in errors:
        errors[api_settings.NON_FIELD_ERRORS_KEY] = errors.pop(NON_FIELD_ERRORS)
    return serializers.ValidationError(errors)


STATS_FIELDS = [
    "matchs_joues", "victoires", "nuls", "defaites",
    "buts_marques", "buts_encaisses", "difference_buts", "points",
]


class EquipeSerializer(serializers.ModelSerializer):
    nb_joueurs = serializers.IntegerField(source="effectif", read_only=True)
    difference_buts = serializers.IntegerField(read_only=True)

    class Meta:
        model = Equipe
        fields = ["id", "nom", "ville", "nb_joueurs", *STATS_FIELDS]
        read_only_fields = STATS_FIELDS


class ClassementSerializer(serializers.ModelSerializer):
    rang = serializers.SerializerMethodField()
    difference_buts = serializers.IntegerField(read_only=True)

    class Meta:
        model = Equipe
        fields = ["rang", "id", "nom", "ville", *STATS_FIELDS]

    @extend_schema_field(serializers.IntegerField())
    def get_rang(self, equipe):
        return self.context["rangs"][equipe.pk]


class JoueurSerializer(serializers.ModelSerializer):
    poste_display = serializers.CharField(source="get_poste_display", read_only=True)
    equipe_nom = serializers.CharField(source="equipe.nom", read_only=True, default=None)

    class Meta:
        model = Joueur
        fields = ["id", "nom", "poste", "poste_display", "equipe", "equipe_nom"]

    def validate(self, attrs):
        # Reuse the model rule (Equipe.valider_effectif) instead of duplicating it.
        equipe = attrs.get("equipe", getattr(self.instance, "equipe", None))
        if equipe is not None:
            try:
                equipe.valider_effectif(self.instance)
            except DjangoValidationError as exc:
                raise django_to_drf_errors(exc)
        return attrs


class MatchSerializer(serializers.ModelSerializer):
    equipe_domicile_nom = serializers.CharField(source="equipe_domicile.nom", read_only=True)
    equipe_exterieur_nom = serializers.CharField(source="equipe_exterieur.nom", read_only=True)
    est_joue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Match
        fields = [
            "id", "equipe_domicile", "equipe_domicile_nom", "equipe_exterieur", "equipe_exterieur_nom",
            "buts_domicile", "buts_exterieur", "est_joue",
        ]

    def validate(self, attrs):
        # Validate a candidate instance with the model rules and DB constraints
        # (different teams, unique pair in any order, both scores or none).
        candidat = copy.copy(self.instance) if self.instance else Match()
        for field, value in attrs.items():
            setattr(candidat, field, value)
        try:
            candidat.full_clean()
        except DjangoValidationError as exc:
            raise django_to_drf_errors(exc)
        return attrs


class RechercheParamsSerializer(serializers.Serializer):
    """Validate /api/recherche/ query parameters."""

    q = serializers.CharField(required=False, allow_blank=True, max_length=100, default="")
    poste = serializers.ChoiceField(choices=Joueur.Poste.choices, required=False)
    type = serializers.ChoiceField(choices=["equipes", "joueurs"], required=False)


class RechercheResultatSerializer(serializers.Serializer):
    """Shape of the /api/recherche/ response (used for the OpenAPI schema)."""

    moteur = serializers.ChoiceField(choices=["elasticsearch", "base de données"])
    q = serializers.CharField()
    equipes = EquipeSerializer(many=True)
    joueurs = JoueurSerializer(many=True)


# --- Query parameter validation for list filters -------------------------------

class JoueurFiltresSerializer(serializers.Serializer):
    equipe = serializers.IntegerField(required=False, help_text="Id de l'équipe")
    poste = serializers.ChoiceField(choices=Joueur.Poste.choices, required=False)
    sans_equipe = serializers.BooleanField(
        required=False, allow_null=True, default=None, help_text="true : uniquement les joueurs sans équipe"
    )


class MatchFiltresSerializer(serializers.Serializer):
    equipe = serializers.IntegerField(required=False, help_text="Matchs de cette équipe (domicile ou extérieur)")
    joue = serializers.BooleanField(
        required=False, allow_null=True, default=None, help_text="true : matchs joués, false : à jouer"
    )
