from rest_framework import serializers

from .models import Equipe, Joueur


class EquipeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Equipe
        fields = ["id", "nom", "ville"]


class JoueurSerializer(serializers.ModelSerializer):
    poste_display = serializers.CharField(source="get_poste_display", read_only=True)

    class Meta:
        model = Joueur
        fields = ["id", "nom", "poste", "poste_display"]
