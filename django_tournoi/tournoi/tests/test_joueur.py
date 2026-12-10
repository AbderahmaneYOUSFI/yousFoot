from django import forms as django_forms
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.forms import JoueurForm
from tournoi.models import Joueur
from tournoi.serializers import JoueurSerializer


class JoueurModelTests(TestCase):
    def test_create_joueur(self):
        joueur = Joueur.objects.create(nom="Hugo Lloris", poste=Joueur.Poste.GARDIEN)
        self.assertEqual(str(joueur), "Hugo Lloris (Gardien)")

    def test_poste_choices_match_brief(self):
        self.assertEqual(
            [label for _, label in Joueur.Poste.choices],
            ["Gardien", "Défenseur", "Milieu", "Attaquant"],
        )

    def test_invalid_poste_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            Joueur(nom="X", poste="arbitre").full_clean()
        self.assertIn("poste", ctx.exception.message_dict)

    def test_nom_required(self):
        with self.assertRaises(ValidationError) as ctx:
            Joueur(nom="", poste=Joueur.Poste.MILIEU).full_clean()
        self.assertIn("nom", ctx.exception.message_dict)


class JoueurSerializerTests(TestCase):
    def test_serializer_exposes_poste_label(self):
        joueur = Joueur.objects.create(nom="N'Golo Kanté", poste=Joueur.Poste.MILIEU)
        data = JoueurSerializer(joueur).data
        self.assertEqual(data["poste"], "milieu")
        self.assertEqual(data["poste_display"], "Milieu")

    def test_serializer_rejects_invalid_poste(self):
        serializer = JoueurSerializer(data={"nom": "X", "poste": "arbitre"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("poste", serializer.errors)


class JoueurRoutingTests(TestCase):
    def test_routes(self):
        self.assertEqual(reverse("joueur-list"), "/api/joueurs/")
        self.assertEqual(reverse("joueur-detail", args=[1]), "/api/joueurs/1/")
        self.assertEqual(reverse("joueurs"), "/joueurs/")


class JoueurApiTests(APITestCase):
    def test_create_and_list_joueurs(self):
        response = self.client.post(
            reverse("joueur-list"), {"nom": "Kylian Mbappé", "poste": "attaquant"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        response = self.client.get(reverse("joueur-list"))
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["poste_display"], "Attaquant")

    def test_create_joueur_invalid_poste(self):
        response = self.client.post(
            reverse("joueur-list"), {"nom": "X", "poste": "arbitre"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class JoueurFrontTests(TestCase):
    def test_form_uses_dropdown_for_poste(self):
        form = JoueurForm()
        self.assertIsInstance(form.fields["poste"].widget, django_forms.Select)
        values = [value for value, _ in form.fields["poste"].choices if value]
        self.assertEqual(values, ["gardien", "defenseur", "milieu", "attaquant"])

    def test_page_renders_select(self):
        response = self.client.get(reverse("joueurs"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tournoi/joueurs.html")
        self.assertContains(response, '<select name="poste"')
        self.assertContains(response, "Défenseur")

    def test_form_post_creates_joueur(self):
        response = self.client.post(reverse("joueurs"), {"nom": "Hugo Lloris", "poste": "gardien"})
        self.assertRedirects(response, reverse("joueurs"))
        self.assertTrue(Joueur.objects.filter(nom="Hugo Lloris").exists())

    def test_form_post_invalid_poste(self):
        response = self.client.post(reverse("joueurs"), {"nom": "X", "poste": "arbitre"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("poste", response.context["form"].errors)
