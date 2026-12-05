import uuid
from datetime import timedelta

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from backend_interven_pro.models import (
    AdresseClient, Client, Devis, Entreprise, Equipement, Facture,
    HistoriqueStatutIntervention, Intervention, LigneDevis, LigneFacture, Notification,
    Paiement, PhotoIntervention, PieceUtilisee, PlanAbonnement, RapportIntervention,
    Service, Utilisateur, prochain_numero,
)


class TenantSerializerMixin:
    """Valide que les objets liés (client, équipement, etc.) appartiennent à la même entreprise."""
    def validate(self, attrs):
        attrs = super().validate(attrs)
        request = self.context.get("request")
        entreprise = request.user.entreprise if request else None

        if entreprise:
            for field_name, value in attrs.items():
                if hasattr(value, "entreprise_id") and value.entreprise_id != entreprise.id:
                    raise serializers.ValidationError({
                        field_name: "Cet élément n'appartient pas à votre entreprise."
                    })
        return attrs


# --- Clients, Adresses, Équipements, Services ---
class AdresseClientSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = AdresseClient
        fields = ["id", "client", "libelle", "adresse", "quartier", "ville", "latitude", "longitude", "principale"]

    def _normaliser_principale(self, adresse):
        """Une seule adresse principale par client ; la première adresse l'est d'office."""
        autres = AdresseClient.objects.filter(client=adresse.client).exclude(pk=adresse.pk)
        if adresse.principale:
            autres.filter(principale=True).update(principale=False)
        elif not autres.filter(principale=True).exists():
            adresse.principale = True
            adresse.save(update_fields=["principale"])

    @transaction.atomic
    def create(self, validated_data):
        adresse = super().create(validated_data)
        self._normaliser_principale(adresse)
        return adresse

    @transaction.atomic
    def update(self, instance, validated_data):
        adresse = super().update(instance, validated_data)
        self._normaliser_principale(adresse)
        return adresse


class AdresseClientInlineSerializer(serializers.ModelSerializer):
    """Adresse envoyée ou renvoyée à l'intérieur d'un client (sans champ « client »)."""
    class Meta:
        model = AdresseClient
        fields = ["id", "libelle", "adresse", "quartier", "ville", "latitude", "longitude", "principale"]
        read_only_fields = ["id"]


class ClientSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    adresses = AdresseClientInlineSerializer(many=True, required=False)

    class Meta:
        model = Client
        fields = ["id", "nom", "type", "telephone", "whatsapp", "email", "notes", "adresses", "created_at"]

    def validate_telephone(self, value):
        entreprise = self.context["request"].user.entreprise
        qs = Client.objects.pour(entreprise).filter(telephone=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Un client possède déjà ce numéro de téléphone.")
        return value.strip()

    def _ecrire_adresses(self, client, adresses):
        """La 1re adresse reçue met à jour l'adresse principale existante (ou la crée) ;
        les suivantes sont ajoutées. Il reste toujours exactement une adresse principale."""
        if not adresses:
            return
        existante = client.adresses.order_by("-principale", "id").first()
        premiere = None
        for i, donnees in enumerate(adresses):
            if i == 0 and existante:
                for champ, valeur in donnees.items():
                    setattr(existante, champ, valeur)
                existante.save()
                adresse = existante
            else:
                adresse = AdresseClient.objects.create(
                    entreprise=client.entreprise, client=client, **donnees)
            if i == 0:
                premiere = adresse
        if premiere.principale:
            client.adresses.exclude(pk=premiere.pk).update(principale=False)
        elif not client.adresses.filter(principale=True).exists():
            premiere.principale = True
            premiere.save(update_fields=["principale"])

    @transaction.atomic
    def create(self, validated_data):
        adresses = validated_data.pop("adresses", [])
        client = super().create(validated_data)
        self._ecrire_adresses(client, adresses)
        return client

    @transaction.atomic
    def update(self, instance, validated_data):
        adresses = validated_data.pop("adresses", None)
        client = super().update(instance, validated_data)
        self._ecrire_adresses(client, adresses)
        return client


class EquipementSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Equipement
        fields = ["id", "client", "adresse", "type", "marque", "modele", "numero_serie", "emplacement", "date_installation"]


class ServiceSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["id", "nom", "description", "prix_indicatif", "actif"]


# --- Pièces et Photos (Séparation Technicien / Gestion) ---
class PieceTechnicienSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    """Jamais de prix pour le technicien."""
    class Meta:
        model = PieceUtilisee
        fields = ["id", "designation", "quantite"]


class PieceGestionSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PieceUtilisee
        fields = ["id", "designation", "quantite", "prix_unitaire"]


class PhotoInterventionSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    # Déclaré à la main : sans cela DRF ajoute un contrôle d'unicité qui bloquerait le renvoi
    # d'une photo déjà reçue (envoi hors connexion rejoué).
    uuid_client = serializers.UUIDField(required=False)

    class Meta:
        model = PhotoIntervention
        fields = ["id", "uuid_client", "type", "fichier", "legende", "created_at", "rapport"]
        read_only_fields = ["rapport", "created_at"]

    def create(self, validated_data):
        uuid_client = validated_data.get("uuid_client")
        if uuid_client:
            existante = PhotoIntervention.objects.filter(
                uuid_client=uuid_client, entreprise=validated_data.get("entreprise")).first()
            if existante:  # idempotence : on ne duplique pas
                return existante
        return super().create(validated_data)


# --- Rapport d'intervention (Compatible hors-ligne Flutter) ---
class RapportInterventionSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    # Même raison que pour les photos : le renvoi du même uuid_client doit être accepté.
    uuid_client = serializers.UUIDField(required=False)
    photos = PhotoInterventionSerializer(many=True, read_only=True)
    soumettre = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = RapportIntervention
        fields = [
            "id", "uuid_client", "diagnostic", "travaux_realises", "observations",
            "signature", "nom_signataire", "redige_le", "soumis_le", "pdf", "pieces", "photos",
            "soumettre"
        ]
        read_only_fields = ["soumis_le", "pdf"]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        # Le technicien ne voit jamais les prix des pièces.
        # (utilisateur anonyme, ex. génération du schéma : on prend la variante complète)
        if getattr(user, "role", None) == Utilisateur.Role.TECHNICIEN:
            fields["pieces"] = PieceTechnicienSerializer(many=True, required=False)
        else:
            fields["pieces"] = PieceGestionSerializer(many=True, required=False)
        return fields

    @transaction.atomic
    def create(self, validated_data):
        pieces_data = validated_data.pop("pieces", None)
        soumettre = validated_data.pop("soumettre", False)
        uuid_client = validated_data.pop("uuid_client", None) or uuid.uuid4()
        redige_le = validated_data.pop("redige_le", None)
        intervention = self.context["intervention"]
        user = self.context["request"].user
        entreprise = user.entreprise

        # Idempotence hors-ligne : un renvoi du même rapport met à jour au lieu de dupliquer.
        # La recherche est limitée à l'entreprise (on ne peut pas toucher le rapport d'un autre).
        rapport = (
            RapportIntervention.objects.filter(entreprise=entreprise, uuid_client=uuid_client).first()
            or RapportIntervention.objects.filter(entreprise=entreprise, intervention=intervention).first()
        )
        if rapport:
            if rapport.intervention_id != intervention.id:
                raise serializers.ValidationError(
                    {"uuid_client": "Ce rapport appartient à une autre intervention."})
            for champ, valeur in validated_data.items():
                setattr(rapport, champ, valeur)
            if redige_le:
                rapport.redige_le = redige_le
            rapport.save()
        else:
            rapport = RapportIntervention.objects.create(
                entreprise=entreprise, intervention=intervention, technicien=user,
                uuid_client=uuid_client, redige_le=redige_le or timezone.now(), **validated_data)

        if pieces_data is not None:  # liste fournie (même vide) : on remplace les pièces
            rapport.pieces.all().delete()
            for p in pieces_data:
                PieceUtilisee.objects.create(entreprise=entreprise, rapport=rapport, **p)

        if soumettre and not rapport.soumis_le:
            maintenant = timezone.now()
            rapport.soumis_le = maintenant
            rapport.save(update_fields=["soumis_le"])
            if intervention.statut != Intervention.Statut.TERMINEE:
                ancien = intervention.statut
                intervention.statut = Intervention.Statut.TERMINEE
                intervention.fin_le = intervention.fin_le or maintenant
                intervention.save(update_fields=["statut", "fin_le", "updated_at"])
                HistoriqueStatutIntervention.objects.create(
                    entreprise=entreprise, intervention=intervention, ancien_statut=ancien,
                    nouveau_statut=intervention.statut, utilisateur=user)

        return rapport


# --- Interventions ---
class InterventionSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    # Informations nécessaires au technicien sur le terrain (lecture seule, jamais de prix)
    client_telephone = serializers.CharField(source="client.telephone", read_only=True)
    client_whatsapp = serializers.CharField(source="client.whatsapp", read_only=True)
    adresse_detail = AdresseClientSerializer(source="adresse", read_only=True)
    equipement_detail = EquipementSerializer(source="equipement", read_only=True)
    service_nom = serializers.SerializerMethodField()
    technicien_nom = serializers.SerializerMethodField()
    rapport = RapportInterventionSerializer(read_only=True)

    class Meta:
        model = Intervention
        fields = [
            "id", "numero", "client", "client_nom", "client_telephone", "client_whatsapp",
            "equipement", "equipement_detail", "adresse", "adresse_detail", "service", "service_nom",
            "description_probleme", "priorite", "statut", "date_prevue", "duree_prevue_min",
            "technicien", "technicien_nom", "depart_le", "arrivee_le", "debut_le", "fin_le",
            "motif_annulation", "rapport", "created_at"
        ]
        read_only_fields = ["numero", "statut", "depart_le", "arrivee_le", "debut_le", "fin_le"]

    def get_technicien_nom(self, obj):
        return str(obj.technicien) if obj.technicien_id else None

    def get_service_nom(self, obj):
        return obj.service.nom if obj.service_id else None

    def validate(self, attrs):
        attrs = super().validate(attrs)
        client = attrs.get("client") or getattr(self.instance, "client", None)
        for champ in ("equipement", "adresse"):
            objet = attrs.get(champ)
            if client and objet and objet.client_id != client.id:
                raise serializers.ValidationError({champ: "Cet élément n'appartient pas à ce client."})
        technicien = attrs.get("technicien")
        if technicien and technicien.role != Utilisateur.Role.TECHNICIEN:
            raise serializers.ValidationError({"technicien": "Cet utilisateur n'est pas un technicien."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        validated_data["entreprise"] = user.entreprise
        validated_data["cree_par"] = user
        validated_data["numero"] = prochain_numero(user.entreprise, "intervention")
        if validated_data.get("technicien") and validated_data.get("date_prevue"):
            validated_data["statut"] = Intervention.Statut.PLANIFIEE
        interv = super().create(validated_data)
        HistoriqueStatutIntervention.objects.create(
            entreprise=user.entreprise, intervention=interv, ancien_statut="",
            nouveau_statut=interv.statut, utilisateur=user)
        return interv

    @transaction.atomic
    def update(self, instance, validated_data):
        S = Intervention.Statut
        if instance.statut in (S.TERMINEE, S.VALIDEE, S.ANNULEE):
            raise serializers.ValidationError(
                "Une intervention terminée, validée ou annulée ne peut plus être modifiée.")
        instance = super().update(instance, validated_data)
        if instance.statut == S.NOUVELLE and instance.technicien_id and instance.date_prevue:
            instance.statut = S.PLANIFIEE
            instance.save(update_fields=["statut", "updated_at"])
            HistoriqueStatutIntervention.objects.create(
                entreprise=instance.entreprise, intervention=instance, ancien_statut=S.NOUVELLE,
                nouveau_statut=S.PLANIFIEE, utilisateur=self.context["request"].user)
        return instance


# --- Devis, Factures & Paiements (Gestion uniquement) ---
class LigneDevisSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = LigneDevis
        fields = ["id", "service", "designation", "quantite", "prix_unitaire", "remise_pct", "total_ligne", "ordre"]
        read_only_fields = ["total_ligne"]


class DevisSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    lignes = LigneDevisSerializer(many=True)
    client_nom = serializers.CharField(source="client.nom", read_only=True)

    class Meta:
        model = Devis
        fields = ["id", "numero", "client", "client_nom", "intervention", "statut", "date_emission", "date_validite", "montant_total", "conditions", "token_public", "lignes"]
        read_only_fields = ["numero", "statut", "montant_total", "date_emission", "token_public"]

    @transaction.atomic
    def create(self, validated_data):
        lignes_data = validated_data.pop("lignes", [])
        user = self.context["request"].user
        validated_data.setdefault("conditions", user.entreprise.conditions_prestation)
        devis = Devis.objects.create(
            entreprise=user.entreprise,
            cree_par=user,
            numero=prochain_numero(user.entreprise, "devis"),
            date_emission=timezone.localdate(),
            **validated_data
        )
        for ligne in lignes_data:
            LigneDevis.objects.create(entreprise=user.entreprise, devis=devis, **ligne)
        devis.recalculer_total()
        return devis

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.statut in (Devis.Statut.ACCEPTE, Devis.Statut.REFUSE):
            raise serializers.ValidationError("Un devis accepté ou refusé ne peut plus être modifié.")
        lignes_data = validated_data.pop("lignes", None)
        instance = super().update(instance, validated_data)
        if lignes_data is not None:  # les lignes envoyées remplacent les anciennes
            instance.lignes.all().delete()
            for ligne in lignes_data:
                LigneDevis.objects.create(entreprise=instance.entreprise, devis=instance, **ligne)
            instance.recalculer_total()
        return instance


class LigneFactureSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = LigneFacture
        fields = ["id", "service", "designation", "quantite", "prix_unitaire", "remise_pct", "total_ligne", "ordre"]
        read_only_fields = ["total_ligne"]


class PaiementSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Paiement
        fields = ["id", "facture", "montant", "mode", "date_paiement", "reference", "enregistre_par", "created_at"]
        read_only_fields = ["facture", "enregistre_par"]

    def validate_montant(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant doit être supérieur à 0.")
        return value


class FactureSerializer(TenantSerializerMixin, serializers.ModelSerializer):
    lignes = LigneFactureSerializer(many=True)
    paiements = PaiementSerializer(many=True, read_only=True)
    solde = serializers.IntegerField(read_only=True)
    client_nom = serializers.CharField(source="client.nom", read_only=True)

    class Meta:
        model = Facture
        fields = [
            "id", "numero", "client", "client_nom", "intervention", "devis", "statut",
            "date_emission", "date_echeance", "montant_total", "montant_paye",
            "solde", "motif_annulation", "token_public", "lignes", "paiements"
        ]
        read_only_fields = ["numero", "statut", "date_emission", "montant_total", "montant_paye", "token_public"]

    @transaction.atomic
    def create(self, validated_data):
        lignes_data = validated_data.pop("lignes", [])
        user = self.context["request"].user
        facture = Facture.objects.create(entreprise=user.entreprise, cree_par=user, **validated_data)
        for ligne in lignes_data:
            LigneFacture.objects.create(entreprise=user.entreprise, facture=facture, **ligne)
        facture.montant_total = sum(l.total_ligne for l in facture.lignes.all())
        facture.save(update_fields=["montant_total", "updated_at"])
        return facture

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.statut != Facture.Statut.BROUILLON:
            raise serializers.ValidationError("Une facture émise ne peut plus être modifiée.")
        lignes_data = validated_data.pop("lignes", None)
        instance = super().update(instance, validated_data)
        if lignes_data is not None:  # les lignes envoyées remplacent les anciennes
            instance.lignes.all().delete()
            for ligne in lignes_data:
                LigneFacture.objects.create(entreprise=instance.entreprise, facture=instance, **ligne)
            instance.montant_total = sum(l.total_ligne for l in instance.lignes.all())
            instance.save(update_fields=["montant_total", "updated_at"])
        return instance


class FactureImpayeeSerializer(serializers.ModelSerializer):
    """Ligne de la liste des impayés, avec l'ancienneté de la créance."""
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    client_telephone = serializers.CharField(source="client.telephone", read_only=True)
    solde = serializers.IntegerField(read_only=True)
    anciennete_jours = serializers.SerializerMethodField()
    en_retard = serializers.SerializerMethodField()

    class Meta:
        model = Facture
        fields = [
            "id", "numero", "client", "client_nom", "client_telephone", "statut", "date_emission",
            "date_echeance", "montant_total", "montant_paye", "solde", "anciennete_jours", "en_retard",
        ]

    def _reference(self, obj):
        return obj.date_echeance or obj.date_emission

    def get_anciennete_jours(self, obj):
        reference = self._reference(obj)
        return max((timezone.localdate() - reference).days, 0) if reference else 0

    def get_en_retard(self, obj):
        return bool(obj.date_echeance and obj.date_echeance < timezone.localdate())


# --- Utilisateurs de l'entreprise (gérant uniquement) ---------------------
def _valider_mot_de_passe(password, user=None):
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as e:
        raise serializers.ValidationError({"password": list(e.messages)})


class UtilisateurSerializer(serializers.ModelSerializer):
    """Création et gestion des secrétaires et techniciens par le gérant."""
    ROLES_AUTORISES = (Utilisateur.Role.SECRETAIRE, Utilisateur.Role.TECHNICIEN)

    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})

    class Meta:
        model = Utilisateur
        fields = ["id", "identifiant", "nom", "prenom", "telephone", "email", "role",
                  "is_active", "password", "derniere_connexion", "created_at"]
        read_only_fields = ["derniere_connexion", "created_at"]

    def validate_role(self, value):
        if value not in self.ROLES_AUTORISES:
            raise serializers.ValidationError("Le rôle doit être « secretaire » ou « technicien ».")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        password = attrs.get("password")
        if not self.instance and not password:
            raise serializers.ValidationError({"password": "Le mot de passe est obligatoire."})
        if password:
            _valider_mot_de_passe(password, self.instance)
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return Utilisateur.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
        return instance


# --- Profil de l'entreprise -------------------------------------------------
class EntrepriseProfilSerializer(serializers.ModelSerializer):
    lecture_seule = serializers.BooleanField(read_only=True)

    class Meta:
        model = Entreprise
        fields = [
            "id", "nom", "secteur", "telephone", "email", "ville", "adresse", "logo",
            "numero_fiscal", "mentions_facture", "conditions_prestation",
            "devise", "statut", "date_fin_essai", "date_fin_abonnement", "lecture_seule",
        ]
        read_only_fields = ["devise", "statut", "date_fin_essai", "date_fin_abonnement"]


# --- Notifications -----------------------------------------------------------
class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "titre", "message", "type_objet", "objet_id", "lue", "created_at"]
        read_only_fields = ["titre", "message", "type_objet", "objet_id", "created_at"]


# --- Inscription d'une entreprise -------------------------------------------
class InscriptionEntrepriseSerializer(serializers.Serializer):
    """Crée l'entreprise (période d'essai) et le compte gérant."""
    nom_entreprise = serializers.CharField(max_length=150)
    secteur = serializers.CharField(max_length=100, required=False, default="climatisation_froid")
    telephone = serializers.CharField(max_length=30)
    email = serializers.EmailField()
    ville = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")

    gerant_nom = serializers.CharField(max_length=100)
    gerant_prenom = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    identifiant = serializers.CharField(max_length=150)  # téléphone ou e-mail de connexion
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_identifiant(self, value):
        value = value.strip()
        if Utilisateur.objects.filter(identifiant=value).exists():
            raise serializers.ValidationError("Cet identifiant est déjà utilisé.")
        return value

    def validate(self, attrs):
        _valider_mot_de_passe(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        plan = PlanAbonnement.objects.filter(actif=True).first()
        jours_essai = plan.duree_essai_jours if plan else 14
        entreprise = Entreprise.objects.create(
            nom=validated_data["nom_entreprise"], secteur=validated_data["secteur"],
            telephone=validated_data["telephone"], email=validated_data["email"],
            ville=validated_data["ville"], statut=Entreprise.Statut.ESSAI,
            date_fin_essai=timezone.localdate() + timedelta(days=jours_essai))
        identifiant = validated_data["identifiant"]
        contact = {"email": identifiant} if "@" in identifiant else {"telephone": identifiant}
        return Utilisateur.objects.create_user(
            identifiant=identifiant, password=validated_data["password"],
            nom=validated_data["gerant_nom"], prenom=validated_data["gerant_prenom"],
            role=Utilisateur.Role.GERANT, entreprise=entreprise, **contact)


# --- Pages publiques (lien partagé au client, sans compte) -------------------
class EntreprisePubliqueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Entreprise
        fields = ["nom", "telephone", "email", "ville", "adresse", "logo", "numero_fiscal", "mentions_facture"]


class LignePubliqueSerializer(serializers.Serializer):
    designation = serializers.CharField()
    quantite = serializers.DecimalField(max_digits=10, decimal_places=2)
    prix_unitaire = serializers.IntegerField()
    remise_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    total_ligne = serializers.IntegerField()


class PaiementPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paiement
        fields = ["montant", "mode", "date_paiement"]


class DevisPublicSerializer(serializers.ModelSerializer):
    entreprise = EntreprisePubliqueSerializer(read_only=True)
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    lignes = LignePubliqueSerializer(many=True, read_only=True)

    class Meta:
        model = Devis
        fields = ["numero", "statut", "date_emission", "date_validite", "montant_total",
                  "conditions", "entreprise", "client_nom", "lignes"]


class FacturePubliqueSerializer(serializers.ModelSerializer):
    entreprise = EntreprisePubliqueSerializer(read_only=True)
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    lignes = LignePubliqueSerializer(many=True, read_only=True)
    paiements = PaiementPublicSerializer(many=True, read_only=True)
    solde = serializers.IntegerField(read_only=True)

    class Meta:
        model = Facture
        fields = ["numero", "statut", "date_emission", "date_echeance", "montant_total",
                  "montant_paye", "solde", "motif_annulation", "entreprise", "client_nom",
                  "lignes", "paiements"]