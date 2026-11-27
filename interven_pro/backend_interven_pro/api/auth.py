"""Connexion JWT qui renseigne `Utilisateur.derniere_connexion` (comme la connexion web).

`SIMPLE_JWT["UPDATE_LAST_LOGIN"] = True` ne conviendrait pas : il met à jour `last_login`
(champ hérité de Django), pas `derniere_connexion`.
"""
from django.utils import timezone
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from backend_interven_pro.models import Utilisateur


class ConnexionSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)  # lève une erreur si identifiants invalides
        Utilisateur.objects.filter(pk=self.user.pk).update(derniere_connexion=timezone.now())
        return data


class ConnexionView(TokenObtainPairView):
    serializer_class = ConnexionSerializer