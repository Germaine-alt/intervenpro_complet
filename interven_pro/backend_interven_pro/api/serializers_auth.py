"""Serializers du profil et des mots de passe."""
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from backend_interven_pro.models import Utilisateur


def verifier_mot_de_passe(password, champ, utilisateur=None):
    """Applique les règles de AUTH_PASSWORD_VALIDATORS ; l'erreur est rattachée au champ `champ`."""
    try:
        password_validation.validate_password(password, utilisateur)
    except DjangoValidationError as e:
        raise serializers.ValidationError({champ: list(e.messages)})


class ProfilSerializer(serializers.ModelSerializer):
    """Ce que l'utilisateur peut modifier lui-même. L'identifiant de connexion et le rôle
    ne se changent pas ici (le rôle est géré par le gérant)."""

    class Meta:
        model = Utilisateur
        fields = ["id", "identifiant", "nom", "prenom", "telephone", "email", "role"]
        read_only_fields = ["id", "identifiant", "role"]


class ChangerMotDePasseSerializer(serializers.Serializer):
    ancien_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    nouveau_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_ancien_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate(self, attrs):
        if attrs["nouveau_password"] == attrs["ancien_password"]:
            raise serializers.ValidationError(
                {"nouveau_password": "Le nouveau mot de passe doit être différent de l'ancien."})
        verifier_mot_de_passe(attrs["nouveau_password"], "nouveau_password", self.context["request"].user)
        return attrs


class MotDePasseOublieSerializer(serializers.Serializer):
    identifiant = serializers.CharField(max_length=150)


class ReinitialiserMotDePasseSerializer(serializers.Serializer):
    identifiant = serializers.CharField(max_length=150)
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Le code comporte 6 chiffres."})
    nouveau_password = serializers.CharField(write_only=True, style={"input_type": "password"})