from django.db import models


class Equipe(models.Model):
    nom = models.CharField("nom", max_length=50, unique=True)
    ville = models.CharField("ville", max_length=100)

    class Meta:
        ordering = ["nom"]
        verbose_name = "équipe"
        verbose_name_plural = "équipes"

    def __str__(self):
        return self.nom


class Joueur(models.Model):
    class Poste(models.TextChoices):
        GARDIEN = "gardien", "Gardien"
        DEFENSEUR = "defenseur", "Défenseur"
        MILIEU = "milieu", "Milieu"
        ATTAQUANT = "attaquant", "Attaquant"

    nom = models.CharField("nom", max_length=100)
    poste = models.CharField("poste", max_length=20, choices=Poste.choices)

    class Meta:
        ordering = ["nom"]
        verbose_name = "joueur"
        verbose_name_plural = "joueurs"

    def __str__(self):
        return f"{self.nom} ({self.get_poste_display()})"
