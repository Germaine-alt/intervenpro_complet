"""
IntervenPro — téléchargement des PDF.

  GET /api/v1/devis/<id>/pdf/                     gérant / secrétaire
  GET /api/v1/factures/<id>/pdf/                  gérant / secrétaire
  GET /api/v1/interventions/<id>/rapport/pdf/     gestion, ou technicien assigné (sans prix)
  GET /api/v1/public/devis/<token>/pdf/           client sans compte
  GET /api/v1/public/factures/<token>/pdf/       client sans compte

Paramètre facultatif : ?telecharger=1 force le téléchargement (sinon affichage dans le navigateur).
Le PDF est régénéré à chaque appel (jamais périmé) ; la dernière version est aussi rangée dans le
champ `pdf` du modèle pour les utilisateurs authentifiés.
"""
import logging

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from backend_interven_pro.models import Devis, Facture, Intervention, Paiement, RapportIntervention, Utilisateur
from backend_interven_pro.services import pdf

from .permissions import EstGestion, EstUtilisateurEntreprise
from .views import DevisPublicView, FacturePublicView

logger = logging.getLogger(__name__)

SCHEMA_PDF = extend_schema(
    request=None,
    responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    parameters=[OpenApiParameter("telecharger", OpenApiTypes.BOOL, required=False,
                                 description="1 = forcer le téléchargement")],
)


def _reponse_pdf(request, contenu, nom):
    telecharger = request.query_params.get("telecharger") in ("1", "true", "oui")
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'{"attachment" if telecharger else "inline"}; filename="{nom}"'
    reponse["Cache-Control"] = "private, no-store"
    return reponse


def _ranger(objet, contenu, nom):
    """Copie dans le champ `pdf`. Un échec de stockage ne doit jamais empêcher le téléchargement."""
    try:
        pdf.enregistrer_pdf(objet, contenu, nom)
    except Exception:  # noqa: BLE001
        logger.exception("Impossible de ranger le PDF de %s #%s", objet.__class__.__name__, objet.pk)


class RecuPaiementPdfView(APIView):
    permission_classes = [EstGestion]

    @SCHEMA_PDF
    def get(self, request, pk):
        paiement = get_object_or_404(
            Paiement.objects.pour(request.user.entreprise)
            .select_related("entreprise", "facture", "facture__client")
            .prefetch_related("facture__client__adresses"),
            pk=pk)
        numero = f"REC-{paiement.pk:06d}"
        return _reponse_pdf(request, pdf.pdf_recu(paiement), pdf.nom_fichier("recu", numero))


class DevisPdfView(APIView):
    permission_classes = [EstGestion]

    @SCHEMA_PDF
    def get(self, request, pk):
        devis = get_object_or_404(
            Devis.objects.pour(request.user.entreprise)
            .select_related("entreprise", "client", "intervention").prefetch_related("lignes", "client__adresses"),
            pk=pk)
        contenu, nom = pdf.pdf_devis(devis), pdf.nom_fichier("devis", devis.numero)
        _ranger(devis, contenu, nom)
        return _reponse_pdf(request, contenu, nom)


class FacturePdfView(APIView):
    permission_classes = [EstGestion]

    @SCHEMA_PDF
    def get(self, request, pk):
        facture = get_object_or_404(
            Facture.objects.pour(request.user.entreprise)
            .select_related("entreprise", "client", "devis", "intervention")
            .prefetch_related("lignes", "paiements", "client__adresses"),
            pk=pk)
        contenu, nom = pdf.pdf_facture(facture), pdf.nom_fichier("facture", facture.numero)
        _ranger(facture, contenu, nom)
        return _reponse_pdf(request, contenu, nom)


class RapportPdfView(APIView):
    """Rapport d'une intervention. Le technicien n'accède qu'à ses propres missions ; le PDF ne
    contient aucun prix."""
    permission_classes = [EstUtilisateurEntreprise]

    @SCHEMA_PDF
    def get(self, request, pk):
        interventions = Intervention.objects.pour(request.user.entreprise)
        if request.user.role == Utilisateur.Role.TECHNICIEN:
            interventions = interventions.filter(technicien=request.user)
        intervention = get_object_or_404(interventions, pk=pk)
        rapport = get_object_or_404(
            RapportIntervention.objects.pour(request.user.entreprise)
            .select_related("entreprise", "technicien", "intervention__client", "intervention__equipement",
                           "intervention__adresse", "intervention__service")
            .prefetch_related("pieces", "photos", "intervention__client__adresses"),
            intervention=intervention)
        contenu, nom = pdf.pdf_rapport(rapport), pdf.nom_fichier("rapport", intervention.numero)
        _ranger(rapport, contenu, nom)
        return _reponse_pdf(request, contenu, nom)


class DevisPublicPdfView(APIView):
    """Même règle d'accès que la page publique du devis (jeton + statut) ; rien n'est enregistré."""
    permission_classes = [AllowAny]
    authentication_classes = []

    @SCHEMA_PDF
    def get(self, request, token):
        devis = get_object_or_404(
            DevisPublicView.queryset.all().prefetch_related("client__adresses"), token_public=token)
        return _reponse_pdf(request, pdf.pdf_devis(devis), pdf.nom_fichier("devis", devis.numero))


class FacturePublicPdfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @SCHEMA_PDF
    def get(self, request, token):
        facture = get_object_or_404(
            FacturePublicView.queryset.all().select_related("devis", "intervention")
            .prefetch_related("client__adresses"), token_public=token)
        return _reponse_pdf(request, pdf.pdf_facture(facture), pdf.nom_fichier("facture", facture.numero))