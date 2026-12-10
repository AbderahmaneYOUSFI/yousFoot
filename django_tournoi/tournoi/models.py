from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models.functions import Greatest, Least


class EquipeQuerySet(models.QuerySet):
    def avec_effectif(self):
        """Annotate each team with its number of players (single SQL query).

        Explicit order_by: Meta.ordering is not applied to GROUP BY queries.
        """
        return self.annotate(nb_joueurs=models.Count("joueurs")).order_by("nom")


class Equipe(models.Model):
    MAX_JOUEURS = 11

    nom = models.CharField("nom", max_length=50, unique=True)
    ville = models.CharField("ville", max_length=100)

    # Stored tournament statistics, recomputed from played matches
    # (see services.mettre_a_jour_stats). Never edited by hand.
    matchs_joues = models.PositiveIntegerField("matchs joués", default=0, editable=False)
    victoires = models.PositiveIntegerField(default=0, editable=False)
    nuls = models.PositiveIntegerField(default=0, editable=False)
    defaites = models.PositiveIntegerField("défaites", default=0, editable=False)
    buts_marques = models.PositiveIntegerField("buts marqués", default=0, editable=False)
    buts_encaisses = models.PositiveIntegerField("buts encaissés", default=0, editable=False)
    points = models.PositiveIntegerField(default=0, editable=False)

    objects = EquipeQuerySet.as_manager()

    class Meta:
        ordering = ["nom"]
        verbose_name = "équipe"
        verbose_name_plural = "équipes"

    def __str__(self):
        return self.nom

    @property
    def difference_buts(self):
        return self.buts_marques - self.buts_encaisses

    # --- Squad size rule (max 11 players) -----------------------------------

    @property
    def effectif(self):
        """Number of players; uses the `avec_effectif()` annotation when present."""
        nb = getattr(self, "nb_joueurs", None)
        return nb if nb is not None else self.joueurs.count()

    @property
    def places_restantes(self):
        return max(self.MAX_JOUEURS - self.effectif, 0)

    @property
    def est_complete(self):
        return self.places_restantes == 0

    def valider_effectif(self, joueur=None):
        """Raise ValidationError if `joueur` cannot join this team.

        The player being saved is excluded from the count, so editing a player
        who is already in a full team is still allowed.
        """
        autres = self.joueurs.all()
        if joueur is not None and joueur.pk:
            autres = autres.exclude(pk=joueur.pk)
        if autres.count() >= self.MAX_JOUEURS:
            raise ValidationError(
                {"equipe": f"L'équipe « {self.nom} » a déjà {self.MAX_JOUEURS} joueurs (maximum atteint)."}
            )

    def clean(self):
        super().clean()
        if self.pk and self.joueurs.count() > self.MAX_JOUEURS:
            raise ValidationError(
                f"Une équipe ne peut pas avoir plus de {self.MAX_JOUEURS} joueurs."
            )


class Joueur(models.Model):
    class Poste(models.TextChoices):
        GARDIEN = "gardien", "Gardien"
        DEFENSEUR = "defenseur", "Défenseur"
        MILIEU = "milieu", "Milieu"
        ATTAQUANT = "attaquant", "Attaquant"

    nom = models.CharField("nom", max_length=100)
    poste = models.CharField("poste", max_length=20, choices=Poste.choices)
    equipe = models.ForeignKey(
        Equipe,
        verbose_name="équipe",
        related_name="joueurs",
        on_delete=models.SET_NULL,  # deleting a team frees its players
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["nom"]
        verbose_name = "joueur"
        verbose_name_plural = "joueurs"

    def __str__(self):
        return f"{self.nom} ({self.get_poste_display()})"

    def clean(self):
        super().clean()
        if self.equipe_id:
            self.equipe.valider_effectif(self)

    def save(self, *args, **kwargs):
        # Last line of defence: enforce the squad limit on every save, whatever
        # the entry point (form, API, shell, objects.create). The team row is
        # locked so two concurrent saves cannot both take the 11th spot
        # (effective on PostgreSQL; SQLite serialises writes anyway).
        with transaction.atomic():
            if self.equipe_id:
                equipe = Equipe.objects.select_for_update().get(pk=self.equipe_id)
                equipe.valider_effectif(self)
            super().save(*args, **kwargs)


class Match(models.Model):
    equipe_domicile = models.ForeignKey(
        Equipe, verbose_name="équipe à domicile", related_name="matchs_domicile", on_delete=models.CASCADE
    )
    equipe_exterieur = models.ForeignKey(
        Equipe, verbose_name="équipe à l'extérieur", related_name="matchs_exterieur", on_delete=models.CASCADE
    )
    # Both scores empty = match not played yet (e.g. generated fixture).
    # Explicit MinValueValidator: SQLite does not add one for positive fields.
    buts_domicile = models.PositiveSmallIntegerField(
        "buts domicile", null=True, blank=True, validators=[MinValueValidator(0)]
    )
    buts_exterieur = models.PositiveSmallIntegerField(
        "buts extérieur", null=True, blank=True, validators=[MinValueValidator(0)]
    )

    class Meta:
        ordering = ["id"]
        verbose_name = "match"
        verbose_name_plural = "matchs"
        constraints = [
            models.CheckConstraint(
                check=~Q(equipe_domicile=F("equipe_exterieur")),
                name="match_equipes_differentes",
                violation_error_message="Une équipe ne peut pas jouer contre elle-même.",
            ),
            # One match per pair, whatever the home/away order (A-B == B-A).
            models.UniqueConstraint(
                Least("equipe_domicile", "equipe_exterieur"),
                Greatest("equipe_domicile", "equipe_exterieur"),
                name="match_paire_unique",
                violation_error_message="Ces deux équipes se sont déjà affrontées (un seul match par paire).",
            ),
            models.CheckConstraint(
                check=Q(buts_domicile__isnull=True, buts_exterieur__isnull=True)
                | Q(buts_domicile__isnull=False, buts_exterieur__isnull=False),
                name="match_scores_complets",
                violation_error_message="Renseignez les deux scores, ou aucun si le match n'est pas encore joué.",
            ),
        ]

    def __str__(self):
        if self.est_joue:
            return f"{self.equipe_domicile} {self.buts_domicile} - {self.buts_exterieur} {self.equipe_exterieur}"
        return f"{self.equipe_domicile} - {self.equipe_exterieur} (à jouer)"

    @property
    def est_joue(self):
        return self.buts_domicile is not None and self.buts_exterieur is not None
