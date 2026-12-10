from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Equipe, Joueur


class EquipeSerializer(serializers.ModelSerializer):
    nb_joueurs = serializers.IntegerField(source="effectif", read_only=True)

    class Meta:
        model = Equipe
        fields = ["id", "nom", "ville", "nb_joueurs"]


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
                raise serializers.ValidationError(exc.message_dict)
        return attrs
