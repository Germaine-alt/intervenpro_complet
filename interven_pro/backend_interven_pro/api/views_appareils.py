"""Enregistrement des appareils pour les notifications push.

  POST   /api/v1/auth/appareils/   {token, plateforme?}   enregistre (ou rattache) le token
  DELETE /api/v1/auth/appareils/   {token}                supprime le token (à appeler avant le logout)
"""
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from backend_interven_pro.models import AppareilPush


class AppareilPushSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=255)
    plateforme = serializers.ChoiceField(choices=["android", "ios", "web"], default="android")


class AppareilPushView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = AppareilPushSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        # update_or_create sur le token : si le même téléphone est utilisé par un autre compte,
        # le token est rattaché au nouvel utilisateur (l'ancien ne reçoit plus ses notifications).
        AppareilPush.objects.update_or_create(
            token=s.validated_data["token"],
            defaults={"utilisateur": request.user, "plateforme": s.validated_data["plateforme"]},
        )
        return Response({"detail": "Appareil enregistré."})

    def delete(self, request):
        s = AppareilPushSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        AppareilPush.objects.filter(token=s.validated_data["token"], utilisateur=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)