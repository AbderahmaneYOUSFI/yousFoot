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
