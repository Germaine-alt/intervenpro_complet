import re
import secrets
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.db import transaction
from django.db.models import F, ProtectedError, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from backend_interven_pro.models import (
    AdresseClient, Client, Devis, Equipement, Facture, HistoriqueStatutIntervention,
    Intervention, JournalAudit, LigneFacture, Notification, Paiement,
    Service, Utilisateur
)
from .filters import ClientFilter, DevisFilter, FactureFilter, InterventionFilter
from .permissions import EstGerant, EstGestion, EstMembreEntreprise, EstUtilisateurEntreprise
from .serializers import (
    AdresseClientSerializer, ClientSerializer, DevisPublicSerializer, DevisSerializer,
    EntrepriseProfilSerializer, EquipementSerializer, FactureImpayeeSerializer,
    FacturePubliqueSerializer, FactureSerializer, InscriptionEntrepriseSerializer,
    InterventionSerializer, NotificationSerializer, PaiementSerializer,
    PhotoInterventionSerializer, RapportInterventionSerializer, ServiceSerializer,
    UtilisateurSerializer,
)
from backend_interven_pro.services.push import notifier_par_push

# ---------------------------------------------------------------------
# Mixins utilitaires
# ---------------------------------------------------------------------
class TenantViewSetMixin:
    """Filtre automatiquement toutes les requêtes par l'entreprise de l'utilisateur."""
    permission_classes = [EstUtilisateurEntreprise]

    def get_queryset(self):
        return super().get_queryset().pour(self.request.user.entreprise)

    def perform_create(self, serializer):
        serializer.save(entreprise=self.request.user.entreprise)

    def journaliser(self, action_nom, objet, **details):
        JournalAudit.objects.create(
            entreprise=self.request.user.entreprise,
            utilisateur=self.request.user,
            action=action_nom,
            type_objet=objet.__class__.__name__.lower(),
            objet_id=objet.pk,
            details=details or None,
            adresse_ip=self.request.META.get("REMOTE_ADDR"),
        )


class Conflit(APIException):
    """409 : l'action est refusée à cause de l'état actuel des données (message affichable tel quel)."""
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Action impossible dans l'état actuel."
    default_code = "conflit"


class SuppressionProtegeeMixin:
    """DELETE : un objet qui a un historique (clés étrangères PROTECT) renvoie 409 avec un message
    clair, au lieu d'une erreur 500. À placer AVANT TenantViewSetMixin."""
    message_suppression = "Suppression impossible : cet élément est lié à un historique."

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise Conflit(self.message_suppression)


# ---------------------------------------------------------------------
# Utilitaires : journal, notifications, partage par lien / WhatsApp
# ---------------------------------------------------------------------
def _journaliser(request, action_nom, objet, **details):
    """Version « fonction » du journal d'audit, pour les vues qui ne sont pas des ViewSets."""
    JournalAudit.objects.create(
        entreprise=request.user.entreprise, utilisateur=request.user, action=action_nom,
        type_objet=objet.__class__.__name__.lower(), objet_id=objet.pk,
        details=details or None, adresse_ip=request.META.get("REMOTE_ADDR"))


def _notifier(entreprise, utilisateur, titre, message="", objet=None):
    notification = Notification.objects.create(
        entreprise=entreprise, utilisateur=utilisateur, titre=titre, message=message,
        type_objet=objet.__class__.__name__.lower() if objet else "",
        objet_id=objet.pk if objet else None)
    notifier_par_push(utilisateur.pk, titre, message, notification.type_objet, notification.objet_id)


def _notifier_gestion(entreprise, titre, message="", objet=None):
    """Notifie le gérant et les secrétaires actifs de l'entreprise."""
    destinataires = Utilisateur.objects.filter(
        entreprise=entreprise, is_active=True,
        role__in=[Utilisateur.Role.GERANT, Utilisateur.Role.SECRETAIRE])
    for utilisateur in destinataires:
        _notifier(entreprise, utilisateur, titre, message, objet)


def _numero_whatsapp(*numeros):
    """Premier numéro exploitable au format international (numéros togolais à 8 chiffres : +228)."""
    for numero in numeros:
        chiffres = re.sub(r"\D", "", numero or "")
        if chiffres.startswith("00"):
            chiffres = chiffres[2:]
        if len(chiffres) == 8:
            chiffres = "228" + chiffres
        if chiffres:
            return chiffres
    return ""


def _assurer_token(objet):
    if not objet.token_public:
        objet.token_public = secrets.token_urlsafe(32)
        objet.save(update_fields=["token_public", "updated_at"])
    return objet.token_public


def _infos_partage(request, objet, type_objet):
    """Lien public (devis ou facture) et lien WhatsApp prêt à envoyer au client.

    Si settings.FRONTEND_PUBLIC_URL est défini (ex. https://app.intervenpro.com), le lien
    pointe vers la page publique Angular /d/<token> (devis) ou /f/<token> (facture) ;
    sinon vers l'API publique (pratique en développement)."""
    token = _assurer_token(objet)
    base = getattr(settings, "FRONTEND_PUBLIC_URL", "").rstrip("/")
    if base:
        lien = f"{base}/{'d' if type_objet == 'devis' else 'f'}/{token}"
    else:
        lien = request.build_absolute_uri(
            f"/api/v1/public/{'devis' if type_objet == 'devis' else 'factures'}/{token}/")
    libelle = "votre devis" if type_objet == "devis" else "votre facture"
    message = (f"Bonjour {objet.client.nom}, voici {libelle} {objet.numero} "
               f"de {objet.entreprise.nom} : {lien}")
    numero = _numero_whatsapp(objet.client.whatsapp, objet.client.telephone)
    return {
        "token_public": token,
        "lien": lien,
        "lien_whatsapp": f"https://wa.me/{numero}?text={quote(message)}",
    }


# ---------------------------------------------------------------------
# Profil connecté & Tableau de bord
# ---------------------------------------------------------------------
class MonProfilView(APIView):
    """Retourne les infos de l'utilisateur connecté et l'état de l'abonnement de son entreprise."""
    permission_classes = [EstUtilisateurEntreprise]

    def get(self, request):
        user = request.user
        ent = user.entreprise
        return Response({
            "id": user.id,
            "identifiant": user.identifiant,
            "nom": user.nom,
            "prenom": user.prenom,
            "role": user.role,
            "entreprise": {
                "id": ent.id,
                "nom": ent.nom,
                "devise": ent.devise,
                "statut": ent.statut,
                "lecture_seule": ent.lecture_seule,
                "date_fin_essai": ent.date_fin_essai,
                "date_fin_abonnement": ent.date_fin_abonnement,
            }
        })


class TableauDeBordView(APIView):
    """Les 5 indicateurs clés du cahier des charges (section 6.11) pour le gérant/secrétaire."""
    permission_classes = [EstGestion]

    def get(self, request):
        ent = request.user.entreprise
        maintenant = timezone.now()
        aujourdhui = timezone.localdate()
        debut_semaine = aujourdhui - timedelta(days=aujourdhui.weekday())
        fin_semaine = debut_semaine + timedelta(days=7)
        debut_mois = aujourdhui.replace(day=1)

        S_INT = Intervention.Statut
        S_FAC = Facture.Statut

        interventions = Intervention.objects.pour(ent)
        actives = interventions.exclude(statut=S_INT.ANNULEE)
        factures = Facture.objects.pour(ent)

        return Response({
            "interventions_du_jour": actives.filter(date_prevue__date=aujourdhui).count(),
            "interventions_semaine": actives.filter(
                date_prevue__date__gte=debut_semaine, date_prevue__date__lt=fin_semaine
            ).count(),
            "interventions_en_retard": interventions.filter(
                statut__in=[S_INT.PLANIFIEE, S_INT.EN_COURS], date_prevue__lt=maintenant
            ).count(),
            "interventions_terminees_mois": interventions.filter(
                statut__in=[S_INT.TERMINEE, S_INT.VALIDEE], fin_le__date__gte=debut_mois
            ).count(),
            "ca_facture_mois": factures.exclude(statut__in=[S_FAC.BROUILLON, S_FAC.ANNULEE])
                                       .filter(date_emission__gte=debut_mois)
                                       .aggregate(t=Sum("montant_total"))["t"] or 0,
            "ca_encaisse_mois": Paiement.objects.pour(ent).filter(date_paiement__gte=debut_mois)
                                        .exclude(facture__statut=S_FAC.ANNULEE)
                                        .aggregate(t=Sum("montant"))["t"] or 0,
            "total_impayes": factures.filter(statut__in=[S_FAC.EMISE, S_FAC.PAYEE_PARTIELLEMENT])
                                     .aggregate(t=Sum(F("montant_total") - F("montant_paye")))["t"] or 0,
        })


# ---------------------------------------------------------------------
# Clients, Équipements, Services
# ---------------------------------------------------------------------
class ClientViewSet(SuppressionProtegeeMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Client.objects.prefetch_related("adresses").order_by("nom")
    serializer_class = ClientSerializer
    permission_classes = [EstGestion]
    search_fields = ["nom", "telephone", "whatsapp", "email"]
    filterset_class = ClientFilter
    message_suppression = ("Ce client a un historique (équipements, interventions, devis ou factures) "
                           "et ne peut pas être supprimé.")


class EquipementViewSet(SuppressionProtegeeMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Equipement.objects.all().order_by("-created_at")
    serializer_class = EquipementSerializer
    permission_classes = [EstGestion]
    filterset_fields = ["client"]
    search_fields = ["type", "marque", "modele", "numero_serie", "emplacement", "client__nom"]


class ServiceViewSet(TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Service.objects.all().order_by("nom")
    serializer_class = ServiceSerializer
    search_fields = ["nom", "description"]

    def get_permissions(self):
        if self.action in ["create", "update", "partial_update", "destroy"]:
            return [EstGerant()]
        return [EstGestion()]


# ---------------------------------------------------------------------
# Interventions & Rapports terrain
# ---------------------------------------------------------------------
class InterventionViewSet(SuppressionProtegeeMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Intervention.objects.select_related(
        "client", "technicien", "equipement", "service", "adresse"
    ).order_by("-date_prevue")
    serializer_class = InterventionSerializer
    filterset_class = InterventionFilter
    search_fields = [
        "numero", "description_probleme", "client__nom", "client__telephone",
        "equipement__numero_serie", "equipement__marque", "service__nom",
        "technicien__nom", "technicien__prenom",
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        # Règle métier : le technicien ne voit que ses propres missions
        if self.request.user.role == Utilisateur.Role.TECHNICIEN:
            qs = qs.filter(technicien=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in ["create", "update", "partial_update", "destroy", "valider", "annuler", "generer_facture"]:
            return [EstGestion()]
        return [EstUtilisateurEntreprise()]

    def perform_destroy(self, instance):
        # Seules les demandes jamais commencées et jamais facturées peuvent être supprimées ;
        # ensuite on conserve l'historique et on passe par l'action « annuler ».
        S = Intervention.Statut
        if (instance.statut not in (S.NOUVELLE, S.PLANIFIEE)
                or hasattr(instance, "rapport")
                or instance.devis.exists() or instance.factures.exists()):
            raise Conflit("Cette intervention a déjà été traitée ou documentée : "
                          "annulez-la (avec un motif) au lieu de la supprimer.")
        super().perform_destroy(instance)

    def perform_create(self, serializer):
        interv = serializer.save()
        self.journaliser("creation", interv)
        if interv.technicien_id:
            _notifier(interv.entreprise, interv.technicien, "Nouvelle mission",
                      f"{interv.numero} — {interv.client.nom}", interv)

    def perform_update(self, serializer):
        ancien_technicien = serializer.instance.technicien_id  # avant l'enregistrement
        interv = serializer.save()
        self.journaliser("modification", interv)
        if interv.technicien_id and interv.technicien_id != ancien_technicien:
            _notifier(interv.entreprise, interv.technicien, "Nouvelle mission",
                      f"{interv.numero} — {interv.client.nom}", interv)

    @action(detail=False, methods=["get"])
    def planning(self, request):
        """Calendrier groupé par jour.
        ?vue=jour|semaine (défaut : semaine) &date=AAAA-MM-JJ &technicien=ID
        Les interventions annulées n'apparaissent pas. Le technicien ne voit que les siennes."""
        vue = "jour" if request.query_params.get("vue") == "jour" else "semaine"
        try:
            jour = parse_date(request.query_params.get("date") or "") or timezone.localdate()
        except ValueError:
            raise ValidationError({"date": "Date invalide (format AAAA-MM-JJ)."})
        if vue == "jour":
            debut, nb_jours = jour, 1
        else:
            debut, nb_jours = jour - timedelta(days=jour.weekday()), 7
        fin = debut + timedelta(days=nb_jours)

        interventions = (
            self.filter_queryset(self.get_queryset())
            .exclude(statut=Intervention.Statut.ANNULEE)
            .filter(date_prevue__date__gte=debut, date_prevue__date__lt=fin)
            .order_by("date_prevue")
        )
        par_jour = {debut + timedelta(days=i): [] for i in range(nb_jours)}
        for interv in interventions:
            par_jour[timezone.localtime(interv.date_prevue).date()].append(interv)

        contexte = {"request": request}
        return Response({
            "vue": vue,
            "debut": debut,
            "fin": fin - timedelta(days=1),
            "precedent": debut - timedelta(days=nb_jours),
            "suivant": debut + timedelta(days=nb_jours),
            "jours": [
                {"date": d, "interventions": InterventionSerializer(items, many=True, context=contexte).data}
                for d, items in par_jour.items()
            ],
        })

    @action(detail=True, methods=["post"], url_path="progression/(?P<etape>depart|arrivee|commencer|terminer)")
    def progression(self, request, pk=None, etape=None):
        """Boutons mobiles : Je pars, Je suis arrivé, Commencer, Terminer."""
        interv = self.get_object()
        maintenant = timezone.now()
        S = Intervention.Statut

        if interv.statut not in (S.PLANIFIEE, S.EN_COURS):
            raise ValidationError("Cette intervention n'est plus modifiable.")

        if etape == "depart":
            interv.depart_le = interv.depart_le or maintenant
        elif etape == "arrivee":
            interv.arrivee_le = interv.arrivee_le or maintenant
        elif etape == "commencer":
            if interv.statut != S.PLANIFIEE:
                raise ValidationError("Intervention déjà commencée.")
            interv.statut = S.EN_COURS
            interv.debut_le = maintenant
            HistoriqueStatutIntervention.objects.create(
                entreprise=interv.entreprise, intervention=interv,
                ancien_statut=S.PLANIFIEE, nouveau_statut=S.EN_COURS, utilisateur=request.user
            )
        elif etape == "terminer":
            if interv.statut != S.EN_COURS:
                raise ValidationError("Commencez d'abord l'intervention.")
            interv.fin_le = interv.fin_le or maintenant

        interv.save()
        return Response(InterventionSerializer(interv, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def rapport(self, request, pk=None):
        """Création ou mise à jour du rapport d'intervention (compatible hors-ligne via uuid_client)."""
        interv = self.get_object()
        serializer = RapportInterventionSerializer(
            data=request.data, context={"request": request, "intervention": interv}
        )
        serializer.is_valid(raise_exception=True)
        deja_soumis = bool(getattr(interv, "rapport", None) and interv.rapport.soumis_le)
        rapport = serializer.save()
        if rapport.soumis_le and not deja_soumis:
            self.journaliser("rapport_soumis", interv)
            _notifier_gestion(interv.entreprise, "Rapport soumis",
                              f"{interv.numero} — {interv.client.nom}", interv)
        return Response(
            RapportInterventionSerializer(rapport, context={"request": request}).data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"], url_path="rapport/photos")
    def ajouter_photo(self, request, pk=None):
        """Upload d'une photo avant/après liée au rapport."""
        interv = self.get_object()
        rapport = getattr(interv, "rapport", None)
        if not rapport:
            raise ValidationError("Créez d'abord le rapport avant d'ajouter des photos.")

        serializer = PhotoInterventionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        photo = serializer.save(
            entreprise=request.user.entreprise,
            rapport=rapport,
            taille_octets=(
                request.FILES["fichier"].size
                if "fichier" in request.FILES
                else None
            ),
        )
        return Response(
            PhotoInterventionSerializer(photo).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def valider(self, request, pk=None):
        interv = self.get_object()
        rapport = getattr(interv, "rapport", None)

        if interv.statut != Intervention.Statut.TERMINEE or not (
            rapport and rapport.soumis_le
        ):
            raise ValidationError(
                "Un rapport soumis est requis pour valider l'intervention."
            )

        with transaction.atomic():
            interv.statut = Intervention.Statut.VALIDEE
            interv.valide_par = request.user
            interv.valide_le = timezone.now()
            interv.save(
                update_fields=[
                    "statut",
                    "valide_par",
                    "valide_le",
                    "updated_at",
                ]
            )
            HistoriqueStatutIntervention.objects.create(
                entreprise=interv.entreprise,
                intervention=interv,
                ancien_statut=Intervention.Statut.TERMINEE,
                nouveau_statut=Intervention.Statut.VALIDEE,
                utilisateur=request.user,
            )

        self.journaliser("changement_statut", interv, nouveau="validee")
        return Response({"detail": "Intervention validée."})

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        interv = self.get_object()
        motif = request.data.get("motif", "").strip()

        if not motif:
            raise ValidationError(
                {"motif": "Le motif d'annulation est obligatoire."}
            )

        if interv.statut in (
            Intervention.Statut.VALIDEE,
            Intervention.Statut.ANNULEE,
        ):
            raise ValidationError(
                "Cette intervention ne peut plus être annulée."
            )

        ancien = interv.statut

        with transaction.atomic():
            interv.statut = Intervention.Statut.ANNULEE
            interv.motif_annulation = motif
            interv.save(
                update_fields=["statut", "motif_annulation", "updated_at"]
            )
            HistoriqueStatutIntervention.objects.create(
                entreprise=interv.entreprise,
                intervention=interv,
                ancien_statut=ancien,
                nouveau_statut=Intervention.Statut.ANNULEE,
                utilisateur=request.user,
                commentaire=motif,
            )

        self.journaliser("annulation", interv, motif=motif)
        return Response({"detail": "Intervention annulée."})

    @action(detail=True, methods=["post"], url_path="generer-facture")
    def generer_facture(self, request, pk=None):
        """Crée une facture brouillon pré-remplie avec le service et les pièces chiffrées."""
        interv = self.get_object()
        ent = request.user.entreprise

        with transaction.atomic():
            facture = Facture.objects.create(
                entreprise=ent,
                client=interv.client,
                intervention=interv,
                cree_par=request.user,
            )

            ordre = 0
            if interv.service and interv.service.prix_indicatif is not None:
                LigneFacture.objects.create(
                    entreprise=ent,
                    facture=facture,
                    service=interv.service,
                    designation=interv.service.nom,
                    prix_unitaire=interv.service.prix_indicatif,
                    ordre=ordre,
                )
                ordre += 1

            rapport = getattr(interv, "rapport", None)
            for piece in rapport.pieces.all() if rapport else []:
                if piece.prix_unitaire is not None:
                    ordre += 1
                    LigneFacture.objects.create(
                        entreprise=ent,
                        facture=facture,
                        designation=piece.designation,
                        quantite=piece.quantite,
                        prix_unitaire=piece.prix_unitaire,
                        ordre=ordre,
                    )

            facture.montant_total = sum(
                ligne.total_ligne for ligne in facture.lignes.all()
            )
            facture.save(update_fields=["montant_total", "updated_at"])

        self.journaliser(
            "creation", facture, depuis_intervention=interv.numero
        )
        return Response(
            FactureSerializer(facture).data,
            status=status.HTTP_201_CREATED,
        )


# ---------------------------------------------------------------------
# Devis, Factures & Paiements
# ---------------------------------------------------------------------
class DevisViewSet(SuppressionProtegeeMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Devis.objects.prefetch_related("lignes").order_by("-created_at")
    serializer_class = DevisSerializer
    permission_classes = [EstGestion]
    filterset_class = DevisFilter
    search_fields = ["numero", "client__nom"]

    def perform_create(self, serializer):
        devis = serializer.save()
        self.journaliser("creation", devis)

    def perform_destroy(self, instance):
        if instance.statut not in (Devis.Statut.BROUILLON, Devis.Statut.REFUSE):
            raise Conflit("Un devis envoyé ou accepté ne peut pas être supprimé.")
        super().perform_destroy(instance)

    TRANSITIONS = {
        "envoyer": ((Devis.Statut.BROUILLON,), Devis.Statut.ENVOYE),
        "accepter": ((Devis.Statut.BROUILLON, Devis.Statut.ENVOYE), Devis.Statut.ACCEPTE),
        "refuser": ((Devis.Statut.BROUILLON, Devis.Statut.ENVOYE), Devis.Statut.REFUSE),
    }

    def _changer_statut(self, nom_action):
        devis = self.get_object()
        departs, arrivee = self.TRANSITIONS[nom_action]
        if devis.statut not in departs:
            raise ValidationError("Ce changement de statut n'est pas possible.")
        if nom_action == "envoyer" and not devis.lignes.exists():
            raise ValidationError("Ajoutez au moins une ligne avant d'envoyer le devis.")
        ancien = devis.statut
        devis.statut = arrivee
        devis.save(update_fields=["statut", "updated_at"])
        self.journaliser("changement_statut", devis, ancien=ancien, nouveau=arrivee)
        return devis

    @action(detail=True, methods=["post"])
    def envoyer(self, request, pk=None):
        """Brouillon -> envoyé. Renvoie aussi le lien public et le lien WhatsApp à transmettre au client."""
        devis = self._changer_statut("envoyer")
        return Response({**DevisSerializer(devis, context={"request": request}).data,
                         "partage": _infos_partage(request, devis, "devis")})

    @action(detail=True, methods=["post"])
    def accepter(self, request, pk=None):
        devis = self._changer_statut("accepter")
        return Response(DevisSerializer(devis, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def refuser(self, request, pk=None):
        devis = self._changer_statut("refuser")
        return Response(DevisSerializer(devis, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def partager(self, request, pk=None):
        """Retrouve (ou crée) le lien public et le lien WhatsApp d'un devis déjà envoyé."""
        devis = self.get_object()
        if devis.statut == Devis.Statut.BROUILLON:
            raise ValidationError("Envoyez d'abord le devis.")
        return Response(_infos_partage(request, devis, "devis"))

    @action(detail=True, methods=["post"], url_path="transformer-facture")
    def transformer_facture(self, request, pk=None):
        """Transforme un devis accepté en facture brouillon en un clic."""
        devis = self.get_object()

        if devis.statut != Devis.Statut.ACCEPTE:
            raise ValidationError(
                "Seul un devis accepté peut être transformé en facture."
            )

        with transaction.atomic():
            facture = Facture.objects.create(
                entreprise=devis.entreprise,
                client=devis.client,
                intervention=devis.intervention,
                devis=devis,
                cree_par=request.user,
            )

            for ligne in devis.lignes.all():
                LigneFacture.objects.create(
                    entreprise=devis.entreprise,
                    facture=facture,
                    service=ligne.service,
                    designation=ligne.designation,
                    quantite=ligne.quantite,
                    prix_unitaire=ligne.prix_unitaire,
                    remise_pct=ligne.remise_pct,
                    ordre=ligne.ordre,
                )

            facture.montant_total = sum(
                ligne.total_ligne for ligne in facture.lignes.all()
            )
            facture.save(update_fields=["montant_total", "updated_at"])

        self.journaliser("creation", facture, depuis_devis=devis.numero)
        return Response(
            FactureSerializer(facture).data,
            status=status.HTTP_201_CREATED,
        )


class FactureViewSet(SuppressionProtegeeMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Facture.objects.prefetch_related(
        "lignes", "paiements"
    ).order_by("-created_at")
    serializer_class = FactureSerializer
    permission_classes = [EstGestion]
    filterset_class = FactureFilter
    search_fields = ["numero", "client__nom"]
    message_suppression = ("Cette facture a des paiements enregistrés : annulez-la au lieu de la supprimer.")

    def perform_create(self, serializer):
        facture = serializer.save()
        self.journaliser("creation", facture)

    def perform_update(self, serializer):
        if serializer.instance.statut != Facture.Statut.BROUILLON:
            raise PermissionDenied(
                "Une facture émise ne peut plus être modifiée."
            )
        serializer.save()

    def perform_destroy(self, instance):
        # Seul un brouillon (sans numéro) peut disparaître : on garde la numérotation sans trou.
        if instance.statut != Facture.Statut.BROUILLON:
            raise Conflit("Seul un brouillon peut être supprimé : annulez la facture émise avec un motif.")
        super().perform_destroy(instance)

    @action(detail=False, methods=["get"])
    def impayes(self, request):
        """Factures émises non soldées, avec ancienneté de la créance, les plus anciennes d'abord.
        Filtres : ?client=ID"""
        factures = (
            self.filter_queryset(Facture.objects.pour(request.user.entreprise))
            .filter(statut__in=[Facture.Statut.EMISE, Facture.Statut.PAYEE_PARTIELLEMENT])
            .select_related("client")
            .order_by("date_echeance", "date_emission")
        )
        total = factures.aggregate(t=Sum(F("montant_total") - F("montant_paye")))["t"] or 0
        donnees = FactureImpayeeSerializer(factures, many=True).data
        return Response({"nombre": len(donnees), "total_impaye": total, "factures": donnees})

    @action(detail=True, methods=["post"])
    def partager(self, request, pk=None):
        """Lien public et lien WhatsApp d'une facture émise."""
        facture = self.get_object()
        if facture.statut == Facture.Statut.BROUILLON:
            raise ValidationError("Émettez d'abord la facture.")
        return Response(_infos_partage(request, facture, "facture"))

    @action(detail=True, methods=["post"])
    def emettre(self, request, pk=None):
        facture = self.get_object()

        if facture.statut != Facture.Statut.BROUILLON:
            raise ValidationError("Facture déjà émise.")

        if not facture.lignes.exists() or facture.montant_total <= 0:
            raise ValidationError(
                "La facture doit contenir au moins une ligne valide."
            )

        facture.emettre()
        _assurer_token(facture)  # lien public de la facture
        self.journaliser("emission", facture, numero=facture.numero)
        return Response(FactureSerializer(facture).data)

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        facture = self.get_object()
        motif = request.data.get("motif", "").strip()

        if facture.statut in (
            Facture.Statut.BROUILLON,
            Facture.Statut.ANNULEE,
        ):
            raise ValidationError(
                "Seule une facture émise peut être annulée."
            )

        if not motif:
            raise ValidationError(
                {"motif": "Le motif d'annulation est obligatoire."}
            )

        facture.statut = Facture.Statut.ANNULEE
        facture.motif_annulation = motif
        facture.annulee_le = timezone.now()
        facture.save(
            update_fields=[
                "statut",
                "motif_annulation",
                "annulee_le",
                "updated_at",
            ]
        )
        self.journaliser("annulation", facture, motif=motif)
        return Response(FactureSerializer(facture).data)

    @action(detail=True, methods=["post"])
    def paiements(self, request, pk=None):
        """Enregistre un paiement sur la facture et met à jour le solde."""
        facture = self.get_object()

        if facture.statut not in (
            Facture.Statut.EMISE,
            Facture.Statut.PAYEE_PARTIELLEMENT,
        ):
            raise ValidationError(
                "Cette facture ne peut pas recevoir de paiement."
            )

        serializer = PaiementSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        montant = serializer.validated_data["montant"]
        confirmer = request.data.get("confirmer_depassement", False)

        if montant > facture.solde and not confirmer:
            raise ValidationError(
                {
                    "confirmer_depassement": (
                        f"Le montant dépasse le solde restant "
                        f"({facture.solde} FCFA)."
                    )
                }
            )

        with transaction.atomic():
            paiement = serializer.save(
                entreprise=request.user.entreprise,
                facture=facture,
                enregistre_par=request.user,
            )
            facture.enregistrer_paiement_total()

        self.journaliser(
            "paiement",
            paiement,
            facture=facture.numero,
            montant=paiement.montant,
        )
        return Response(
            FactureSerializer(facture).data,
            status=status.HTTP_201_CREATED,
        )


# ---------------------------------------------------------------------
# Paiements (lecture : l'enregistrement se fait via POST /factures/<id>/paiements/)
# ---------------------------------------------------------------------
class PaiementViewSet(TenantViewSetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                      viewsets.GenericViewSet):
    queryset = Paiement.objects.select_related("facture", "facture__client").order_by("-date_paiement", "-id")
    serializer_class = PaiementSerializer
    permission_classes = [EstGestion]
    filterset_fields = ["facture", "mode"]
    search_fields = ["reference", "facture__numero", "facture__client__nom"]


# ---------------------------------------------------------------------
# Adresses des clients
# ---------------------------------------------------------------------
class AdresseClientViewSet(TenantViewSetMixin, viewsets.ModelViewSet):
    """Ajout et modification des adresses d'un client (?client=ID pour filtrer)."""
    queryset = AdresseClient.objects.select_related("client").order_by("client_id", "-principale", "id")
    serializer_class = AdresseClientSerializer
    permission_classes = [EstGestion]
    filterset_fields = ["client"]


# ---------------------------------------------------------------------
# Utilisateurs de l'entreprise (gérant) — pas de suppression : on désactive (is_active)
# ---------------------------------------------------------------------
class UtilisateurViewSet(
    TenantViewSetMixin, mixins.CreateModelMixin, mixins.ListModelMixin,
    mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet,
):
    queryset = Utilisateur.objects.all()
    serializer_class = UtilisateurSerializer
    permission_classes = [EstGerant]
    filterset_fields = ["role", "is_active"]
    search_fields = ["nom", "prenom", "identifiant"]

    def get_queryset(self):
        # Secrétaires et techniciens de MON entreprise uniquement
        return Utilisateur.objects.filter(
            entreprise=self.request.user.entreprise,
            role__in=UtilisateurSerializer.ROLES_AUTORISES,
        ).order_by("role", "nom")

    def perform_create(self, serializer):
        utilisateur = serializer.save(entreprise=self.request.user.entreprise)
        self.journaliser("creation", utilisateur)

    def perform_update(self, serializer):
        utilisateur = serializer.save()
        self.journaliser("modification", utilisateur)


# ---------------------------------------------------------------------
# Notifications de l'utilisateur connecté
# ---------------------------------------------------------------------
class NotificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [EstMembreEntreprise]  # marquer « lu » reste possible en lecture seule
    filterset_fields = ["lue"]

    def get_queryset(self):
        return (Notification.objects.pour(self.request.user.entreprise)
                .filter(utilisateur=self.request.user).order_by("-created_at"))

    @action(detail=True, methods=["post"])
    def lire(self, request, pk=None):
        notification = self.get_object()
        if not notification.lue:
            notification.lue = True
            notification.save(update_fields=["lue"])
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=["post"], url_path="tout-lire")
    def tout_lire(self, request):
        nombre = self.get_queryset().filter(lue=False).update(lue=True)
        return Response({"marquees": nombre})

    @action(detail=False, methods=["get"], url_path="non-lues")
    def non_lues(self, request):
        return Response({"nombre": self.get_queryset().filter(lue=False).count()})


# ---------------------------------------------------------------------
# Profil de l'entreprise
# ---------------------------------------------------------------------
class EntrepriseProfilView(generics.RetrieveUpdateAPIView):
    """GET : tous les rôles. PUT/PATCH : gérant uniquement (logo en multipart)."""
    serializer_class = EntrepriseProfilSerializer

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [EstUtilisateurEntreprise()]
        return [EstGerant()]

    def get_object(self):
        return self.request.user.entreprise

    def perform_update(self, serializer):
        entreprise = serializer.save()
        _journaliser(self.request, "modification", entreprise)


# ---------------------------------------------------------------------
# Inscription d'une entreprise (publique, limitée à 5 par heure et par adresse IP)
# ---------------------------------------------------------------------
class InscriptionThrottle(AnonRateThrottle):
    scope = "inscription"
    rate = "5/hour"


class InscriptionView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [InscriptionThrottle]

    @extend_schema(request=InscriptionEntrepriseSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = InscriptionEntrepriseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        gerant = serializer.save()
        entreprise = gerant.entreprise
        refresh = RefreshToken.for_user(gerant)  # connexion immédiate après l'inscription
        return Response({
            "utilisateur": {
                "id": gerant.id, "identifiant": gerant.identifiant, "nom": gerant.nom,
                "prenom": gerant.prenom, "role": gerant.role,
            },
            "entreprise": {
                "id": entreprise.id, "nom": entreprise.nom, "statut": entreprise.statut,
                "date_fin_essai": entreprise.date_fin_essai,
            },
            "tokens": {"access": str(refresh.access_token), "refresh": str(refresh)},
        }, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------
# Pages publiques : le client consulte son devis / sa facture via un lien, sans compte
# ---------------------------------------------------------------------
class DevisPublicView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = DevisPublicSerializer
    lookup_field = "token_public"
    lookup_url_kwarg = "token"
    queryset = (Devis.objects.select_related("entreprise", "client").prefetch_related("lignes")
                .filter(token_public__isnull=False,
                        statut__in=[Devis.Statut.ENVOYE, Devis.Statut.ACCEPTE, Devis.Statut.REFUSE]))


class FacturePublicView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = FacturePubliqueSerializer
    lookup_field = "token_public"
    lookup_url_kwarg = "token"
    queryset = (Facture.objects.select_related("entreprise", "client")
                .prefetch_related("lignes", "paiements")
                .filter(token_public__isnull=False).exclude(statut=Facture.Statut.BROUILLON))