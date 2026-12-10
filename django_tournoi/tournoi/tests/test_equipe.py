from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import resolve, reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tournoi.forms import EquipeForm
from tournoi.models import Equipe
from tournoi.serializers import EquipeSerializer


class EquipeModelTests(TestCase):
    def test_create_equipe(self):
        equipe = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        self.assertEqual(str(equipe), "OGC Nice")

    def test_nom_max_50_characters(self):
        equipe = Equipe(nom="x" * 51, ville="Nice")
        with self.assertRaises(ValidationError) as ctx:
            equipe.full_clean()
        self.assertIn("nom", ctx.exception.message_dict)

    def test_nom_exactly_50_characters_is_valid(self):
        Equipe(nom="x" * 50, ville="Nice").full_clean()

    def test_nom_is_unique(self):
        Equipe.objects.create(nom="OGC Nice", ville="Nice")
        with self.assertRaises(ValidationError):
            Equipe(nom="OGC Nice", ville="Antibes").full_clean()

    def test_equipes_ordered_by_nom(self):
        Equipe.objects.create(nom="Zebra FC", ville="A")
        Equipe.objects.create(nom="Alpha FC", ville="B")
        self.assertEqual(
            list(Equipe.objects.values_list("nom", flat=True)), ["Alpha FC", "Zebra FC"]
        )


class EquipeSerializerTests(TestCase):
    def test_serializer_fields(self):
        equipe = Equipe.objects.create(nom="OGC Nice", ville="Nice")
        data = EquipeSerializer(equipe).data
        self.assertEqual(data["nom"], "OGC Nice")
        self.assertEqual(data["ville"], "Nice")
        self.assertIn("id", data)

    def test_serializer_rejects_long_nom(self):
        serializer = EquipeSerializer(data={"nom": "x" * 51, "ville": "Nice"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("nom", serializer.errors)


class EquipeRoutingTests(TestCase):
    def test_api_routes(self):
        self.assertEqual(reverse("equipe-list"), "/api/equipes/")
        self.assertEqual(reverse("equipe-detail", args=[1]), "/api/equipes/1/")

    def test_front_route(self):
        self.assertEqual(reverse("equipes"), "/equipes/")
        self.assertEqual(resolve("/equipes/").url_name, "equipes")


class EquipeApiTests(APITestCase):
    def test_list_equipes(self):
        Equipe.objects.create(nom="OGC Nice", ville="Nice")
        Equipe.objects.create(nom="AS Monaco", ville="Monaco")
        response = self.client.get(reverse("equipe-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)

    def test_create_equipe(self):
        response = self.client.post(
            reverse("equipe-list"), {"nom": "OGC Nice", "ville": "Nice"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Equipe.objects.filter(nom="OGC Nice").exists())

    def test_create_equipe_invalid(self):
        response = self.client.post(
            reverse("equipe-list"), {"nom": "x" * 51, "ville": "Nice"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Equipe.objects.count(), 0)


class EquipeFrontTests(TestCase):
    def test_page_lists_equipes_and_shows_form(self):
        Equipe.objects.create(nom="OGC Nice", ville="Nice")
        response = self.client.get(reverse("equipes"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tournoi/equipes.html")
        self.assertContains(response, "OGC Nice")
        self.assertIsInstance(response.context["form"], EquipeForm)

    def test_form_post_creates_equipe_and_redirects(self):
        response = self.client.post(reverse("equipes"), {"nom": "OGC Nice", "ville": "Nice"})
        self.assertRedirects(response, reverse("equipes"))
        self.assertTrue(Equipe.objects.filter(nom="OGC Nice").exists())

    def test_form_post_invalid_shows_errors(self):
        response = self.client.post(reverse("equipes"), {"nom": "", "ville": "Nice"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(Equipe.objects.count(), 0)
