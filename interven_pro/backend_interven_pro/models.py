from django.db import models

# Create your models here.
"""
IntervenPro MVP v2.0 — modèles Django (app « core »)

Prérequis :
  - Django >= 5.1 (CheckConstraint avec `condition=`), PostgreSQL
  - settings.py : AUTH_USER_MODEL = "core.Utilisateur"
  - Montants en FCFA : entiers (pas de décimales)
"""
import uuid
from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone


# ---------------------------------------------------------------------
# Base multi-entreprise
# ---------------------------------------------------------------------
class TenantQuerySet(models.QuerySet):
    def pour(self, entreprise):
        """Filtre obligatoire : MyModel.objects.pour(request.user.entreprise)."""
        return self.filter(entreprise=entreprise)


class TenantModel(models.Model):
    """Toute table métier appartient à une seule entreprise."""
    entreprise = models.ForeignKey("Entreprise", on_delete=models.PROTECT, related_name="+")
    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True


# ---------------------------------------------------------------------
# 1. Plateforme : entreprise, abonnement, utilisateurs
# ---------------------------------------------------------------------
class Entreprise(models.Model):
    class Statut(models.TextChoices):
        ESSAI = "essai", "Essai"
        ACTIF = "actif", "Actif"
        EXPIRE = "expire", "Expiré"
        SUSPENDU = "suspendu", "Suspendu"

    nom = models.CharField(max_length=150)
    secteur = models.CharField(max_length=100, default="climatisation_froid")
    telephone = models.CharField(max_length=30)
    email = models.EmailField()
    ville = models.CharField(max_length=100, blank=True)
    adresse = models.TextField(blank=True)
    logo = models.ImageField(upload_to="logos/", blank=True, null=True)
    numero_fiscal = models.CharField(max_length=50, blank=True)
    mentions_facture = models.TextField(blank=True)
    conditions_prestation = models.TextField(blank=True)
    devise = models.CharField(max_length=3, default="XOF")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.ESSAI)
    date_fin_essai = models.DateField(null=True, blank=True)
    date_fin_abonnement = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.nom

    @property
    def lecture_seule(self):
        """Compte expiré ou suspendu : lecture seule, aucune donnée supprimée."""
        return self.statut in (self.Statut.EXPIRE, self.Statut.SUSPENDU)


class PlanAbonnement(models.Model):
    nom = models.CharField(max_length=100)
    prix_mensuel = models.PositiveIntegerField()  # FCFA
    duree_essai_jours = models.PositiveIntegerField(default=14)
    actif = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nom} ({self.prix_mensuel} FCFA/mois)"


class PaiementAbonnement(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        CONFIRME = "confirme", "Confirmé"
        ECHOUE = "echoue", "Échoué"
        MANUEL = "manuel", "Manuel"

    entreprise = models.ForeignKey(Entreprise, on_delete=models.PROTECT, related_name="paiements_abonnement")
    plan = models.ForeignKey(PlanAbonnement, on_delete=models.SET_NULL, null=True, blank=True)
    montant = models.PositiveIntegerField()
    mode = models.CharField(max_length=30, default="mobile_money")
    reference_passerelle = models.CharField(max_length=100, null=True, blank=True, unique=True)  # id FedaPay
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    periode_debut = models.DateField(null=True, blank=True)
    periode_fin = models.DateField(null=True, blank=True)
    date_paiement = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(montant__gt=0), name="paiement_abo_montant_pos")]


class UtilisateurManager(BaseUserManager):
    def create_user(self, identifiant, password=None, **extra):
        if not identifiant:
            raise ValueError("L'identifiant (téléphone ou e-mail) est obligatoire.")
        user = self.model(identifiant=identifiant, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, identifiant, password=None, **extra):
        extra.setdefault("role", Utilisateur.Role.SUPER_ADMIN)
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(identifiant, password, **extra)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        SUPER_ADMIN = "super_admin", "Super administrateur"
        GERANT = "gerant", "Gérant"
        SECRETAIRE = "secretaire", "Secrétaire"
        TECHNICIEN = "technicien", "Technicien"

    entreprise = models.ForeignKey(Entreprise, on_delete=models.PROTECT, null=True, blank=True,
                                   related_name="utilisateurs")  # NULL = super admin
    identifiant = models.CharField(max_length=150, unique=True)  # téléphone OU e-mail (connexion)
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100, blank=True)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    derniere_connexion = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UtilisateurManager()
    USERNAME_FIELD = "identifiant"
    REQUIRED_FIELDS = ["nom"]

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(role="super_admin", entreprise__isnull=True)
                           | (~Q(role="super_admin") & Q(entreprise__isnull=False))),
                name="utilisateur_role_entreprise_coherents",
            ),
        ]

    def __str__(self):
        return f"{self.nom} {self.prenom}".strip()


# ---------------------------------------------------------------------
# 2. Clients, adresses, équipements, catalogue
# ---------------------------------------------------------------------
class Client(TenantModel):
    class Type(models.TextChoices):
        PARTICULIER = "particulier", "Particulier"
        ENTREPRISE = "entreprise", "Entreprise"

    nom = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.PARTICULIER)
    telephone = models.CharField(max_length=30)
    whatsapp = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entreprise", "telephone"], name="uq_client_tel")]
        indexes = [models.Index(fields=["entreprise", "nom"])]

    def __str__(self):
        return self.nom


class AdresseClient(TenantModel):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="adresses")
    libelle = models.CharField(max_length=100, blank=True)
    adresse = models.TextField()
    quartier = models.CharField(max_length=100, blank=True)
    ville = models.CharField(max_length=100, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    principale = models.BooleanField(default=False)


class Equipement(TenantModel):
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="equipements")
    adresse = models.ForeignKey(AdresseClient, on_delete=models.SET_NULL, null=True, blank=True)
    type = models.CharField(max_length=100)  # split, cassette, chambre froide...
    marque = models.CharField(max_length=100, blank=True)
    modele = models.CharField(max_length=100, blank=True)
    numero_serie = models.CharField(max_length=100, blank=True)
    emplacement = models.CharField(max_length=150, blank=True)
    date_installation = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Service(TenantModel):
    """Catalogue de services (sert aussi de « type de service » d'une intervention)."""
    nom = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    prix_indicatif = models.PositiveIntegerField(null=True, blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entreprise", "nom"], name="uq_service_nom")]

    def __str__(self):
        return self.nom


# ---------------------------------------------------------------------
# 3. Interventions, historique, rapports, pièces, photos
# ---------------------------------------------------------------------
class Intervention(TenantModel):
    class Statut(models.TextChoices):
        NOUVELLE = "nouvelle", "Nouvelle"
        PLANIFIEE = "planifiee", "Planifiée"
        EN_COURS = "en_cours", "En cours"
        TERMINEE = "terminee", "Terminée"
        VALIDEE = "validee", "Validée"
        ANNULEE = "annulee", "Annulée"

    class Priorite(models.TextChoices):
        NORMALE = "normale", "Normale"
        URGENTE = "urgente", "Urgente"

    numero = models.CharField(max_length=30)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="interventions")
    equipement = models.ForeignKey(Equipement, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="interventions")
    adresse = models.ForeignKey(AdresseClient, on_delete=models.SET_NULL, null=True, blank=True)
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True)
    description_probleme = models.TextField(blank=True)
    priorite = models.CharField(max_length=10, choices=Priorite.choices, default=Priorite.NORMALE)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.NOUVELLE)
    date_prevue = models.DateTimeField(null=True, blank=True)
    duree_prevue_min = models.PositiveIntegerField(null=True, blank=True)
    technicien = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="missions")
    motif_annulation = models.TextField(blank=True)
    # Boutons de progression du technicien
    depart_le = models.DateTimeField(null=True, blank=True)    # « Je pars »
    arrivee_le = models.DateTimeField(null=True, blank=True)   # « Je suis arrivé »
    debut_le = models.DateTimeField(null=True, blank=True)     # « Commencer »
    fin_le = models.DateTimeField(null=True, blank=True)       # « Terminer »
    valide_par = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    valide_le = models.DateTimeField(null=True, blank=True)
    cree_par = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["entreprise", "numero"], name="uq_intervention_numero"),
            models.CheckConstraint(  # annulation = motif obligatoire
                condition=~Q(statut="annulee") | ~Q(motif_annulation=""),
                name="intervention_annulee_motif",
            ),
        ]
        indexes = [
            models.Index(fields=["entreprise", "date_prevue"]),
            models.Index(fields=["technicien", "date_prevue"]),
            models.Index(fields=["entreprise", "statut"]),
        ]

    def __str__(self):
        return self.numero


class HistoriqueStatutIntervention(TenantModel):
    intervention = models.ForeignKey(Intervention, on_delete=models.CASCADE, related_name="historique")
    ancien_statut = models.CharField(max_length=20, blank=True)
    nouveau_statut = models.CharField(max_length=20)
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    commentaire = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class RapportIntervention(TenantModel):
    # uuid généré par le mobile : renvoi hors connexion sans doublon
    uuid_client = models.UUIDField(default=uuid.uuid4, unique=True)
    intervention = models.OneToOneField(Intervention, on_delete=models.PROTECT, related_name="rapport")
    technicien = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name="+")
    diagnostic = models.TextField(blank=True)
    travaux_realises = models.TextField(blank=True)
    observations = models.TextField(blank=True)
    signature = models.ImageField(upload_to="signatures/", blank=True, null=True)
    nom_signataire = models.CharField(max_length=150, blank=True)  # nom du client qui signe
    redige_le = models.DateTimeField(null=True, blank=True)   # saisie sur le téléphone
    soumis_le = models.DateTimeField(null=True, blank=True)   # réception serveur
    pdf = models.FileField(upload_to="rapports/", blank=True, null=True)


class PieceUtilisee(TenantModel):
    rapport = models.ForeignKey(RapportIntervention, on_delete=models.CASCADE, related_name="pieces")
    designation = models.CharField(max_length=200)  # texte libre (pas de stock au MVP)
    quantite = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    prix_unitaire = models.PositiveIntegerField(null=True, blank=True)  # jamais exposé au technicien


class PhotoIntervention(TenantModel):
    class Type(models.TextChoices):
        AVANT = "avant", "Avant"
        APRES = "apres", "Après"
        AUTRE = "autre", "Autre"

    uuid_client = models.UUIDField(default=uuid.uuid4, unique=True)
    rapport = models.ForeignKey(RapportIntervention, on_delete=models.CASCADE, related_name="photos")
    type = models.CharField(max_length=10, choices=Type.choices, default=Type.AUTRE)
    fichier = models.ImageField(upload_to="photos/")
    taille_octets = models.PositiveIntegerField(null=True, blank=True)
    legende = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


# ---------------------------------------------------------------------
# 4. Numérotation, devis, factures, paiements
# ---------------------------------------------------------------------
class CompteurNumerotation(models.Model):
    class TypeDocument(models.TextChoices):
        INTERVENTION = "intervention", "Intervention"
        DEVIS = "devis", "Devis"
        FACTURE = "facture", "Facture"

    entreprise = models.ForeignKey(Entreprise, on_delete=models.CASCADE, related_name="+")
    type_document = models.CharField(max_length=20, choices=TypeDocument.choices)
    annee = models.PositiveSmallIntegerField()
    dernier_numero = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entreprise", "type_document", "annee"],
                                               name="uq_compteur")]


PREFIXES = {"intervention": "INT", "devis": "DEV", "facture": "FAC"}


def prochain_numero(entreprise, type_document):
    """Numéro sans trou (ex. FAC-2026-0001). À appeler dans la transaction qui crée le document."""
    annee = timezone.now().year
    with transaction.atomic():
        compteur, _ = CompteurNumerotation.objects.select_for_update().get_or_create(
            entreprise=entreprise, type_document=type_document, annee=annee)
        compteur.dernier_numero = F("dernier_numero") + 1
        compteur.save(update_fields=["dernier_numero"])
        compteur.refresh_from_db()
        return f"{PREFIXES[type_document]}-{annee}-{compteur.dernier_numero:04d}"


class LigneDocumentBase(TenantModel):
    """Champs communs des lignes de devis et de facture."""
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    designation = models.CharField(max_length=250)
    quantite = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    prix_unitaire = models.PositiveIntegerField()
    remise_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    total_ligne = models.PositiveIntegerField(editable=False, default=0)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["ordre", "id"]

    def save(self, *args, **kwargs):
        brut = Decimal(self.quantite) * self.prix_unitaire
        self.total_ligne = int(round(brut * (1 - Decimal(self.remise_pct) / 100)))
        super().save(*args, **kwargs)


class Devis(TenantModel):
    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        ENVOYE = "envoye", "Envoyé"
        ACCEPTE = "accepte", "Accepté"
        REFUSE = "refuse", "Refusé"

    numero = models.CharField(max_length=30)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="devis")
    intervention = models.ForeignKey(Intervention, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="devis")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    date_emission = models.DateField(null=True, blank=True)
    date_validite = models.DateField(null=True, blank=True)
    montant_total = models.PositiveIntegerField(default=0)
    conditions = models.TextField(blank=True)
    token_public = models.CharField(max_length=64, unique=True, null=True, blank=True)  # lien de partage
    pdf = models.FileField(upload_to="devis/", blank=True, null=True)
    cree_par = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "devis"
        constraints = [models.UniqueConstraint(fields=["entreprise", "numero"], name="uq_devis_numero")]

    def recalculer_total(self):
        self.montant_total = sum(l.total_ligne for l in self.lignes.all())
        self.save(update_fields=["montant_total", "updated_at"])


class LigneDevis(LigneDocumentBase):
    devis = models.ForeignKey(Devis, on_delete=models.CASCADE, related_name="lignes")


class Facture(TenantModel):
    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        EMISE = "emise", "Émise"
        PAYEE_PARTIELLEMENT = "payee_partiellement", "Payée partiellement"
        PAYEE = "payee", "Payée"
        ANNULEE = "annulee", "Annulée"

    numero = models.CharField(max_length=30, null=True, blank=True)  # attribué à l'émission
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="factures")
    intervention = models.ForeignKey(Intervention, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="factures")
    devis = models.ForeignKey(Devis, on_delete=models.SET_NULL, null=True, blank=True, related_name="factures")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    date_emission = models.DateField(null=True, blank=True)
    date_echeance = models.DateField(null=True, blank=True)
    montant_total = models.PositiveIntegerField(default=0)
    montant_paye = models.PositiveIntegerField(default=0)
    motif_annulation = models.TextField(blank=True)
    annulee_le = models.DateTimeField(null=True, blank=True)
    token_public = models.CharField(max_length=64, unique=True, null=True, blank=True)
    pdf = models.FileField(upload_to="factures/", blank=True, null=True)
    cree_par = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["entreprise", "numero"], name="uq_facture_numero",
                                    condition=Q(numero__isnull=False)),
            models.CheckConstraint(condition=Q(statut="brouillon") | Q(numero__isnull=False),
                                   name="facture_numero_si_emise"),
            models.CheckConstraint(condition=~Q(statut="annulee") | ~Q(motif_annulation=""),
                                   name="facture_annulee_motif"),
        ]
        indexes = [models.Index(fields=["entreprise", "statut", "date_echeance"])]

    @property
    def solde(self):
        return self.montant_total - self.montant_paye

    def emettre(self):
        """Brouillon -> émise : attribue le numéro sans trou. Ensuite, plus de modification (règle à
        appliquer dans les vues/serializers) ; en cas d'erreur : annuler et recréer."""
        with transaction.atomic():
            self.numero = prochain_numero(self.entreprise, "facture")
            self.statut = self.Statut.EMISE
            self.date_emission = self.date_emission or timezone.localdate()
            self.save()

    def enregistrer_paiement_total(self):
        """Met à jour montant_paye et le statut à partir des paiements."""
        total = self.paiements.aggregate(s=models.Sum("montant"))["s"] or 0
        self.montant_paye = total
        if total >= self.montant_total > 0:
            self.statut = self.Statut.PAYEE
        elif total > 0:
            self.statut = self.Statut.PAYEE_PARTIELLEMENT
        self.save(update_fields=["montant_paye", "statut", "updated_at"])


class LigneFacture(LigneDocumentBase):
    facture = models.ForeignKey(Facture, on_delete=models.CASCADE, related_name="lignes")


class Paiement(TenantModel):
    class Mode(models.TextChoices):
        ESPECES = "especes", "Espèces"
        MOBILE_MONEY = "mobile_money", "Mobile Money"
        VIREMENT = "virement", "Virement"
        CHEQUE = "cheque", "Chèque"

    facture = models.ForeignKey(Facture, on_delete=models.PROTECT, related_name="paiements")
    montant = models.PositiveIntegerField()
    mode = models.CharField(max_length=20, choices=Mode.choices)
    date_paiement = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=100, blank=True)
    enregistre_par = models.ForeignKey(Utilisateur, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(montant__gt=0), name="paiement_montant_pos")]


# ---------------------------------------------------------------------
# 5. Notifications et journal d'audit
# ---------------------------------------------------------------------
class Notification(TenantModel):
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="notifications")
    titre = models.CharField(max_length=150)
    message = models.TextField(blank=True)
    type_objet = models.CharField(max_length=30, blank=True)  # 'intervention', 'facture'...
    objet_id = models.BigIntegerField(null=True, blank=True)
    lue = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["utilisateur", "lue", "-created_at"])]


class AppareilPush(models.Model):
    """Téléphone d'un utilisateur, pour lui envoyer des notifications push (FCM)."""
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="appareils")
    token = models.CharField(max_length=255, unique=True)
    plateforme = models.CharField(max_length=10, default="android")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    
class JournalAudit(models.Model):
    entreprise = models.ForeignKey(Entreprise, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    action = models.CharField(max_length=50)  # creation, changement_statut, paiement, annulation...
    type_objet = models.CharField(max_length=30)
    objet_id = models.BigIntegerField(null=True, blank=True)
    details = models.JSONField(null=True, blank=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["entreprise", "type_objet", "objet_id"]),
            models.Index(fields=["entreprise", "-created_at"]),
        ]

# ---------------------------------------------------------------------
# 6. Sécurité : mot de passe oublié
# ---------------------------------------------------------------------
class CodeReinitialisation(models.Model):
    """Code à 6 chiffres envoyé par e-mail pour réinitialiser un mot de passe.

    Seule l'empreinte (HMAC) du code est conservée, jamais le code lui-même.
    Valable 15 minutes, 5 essais maximum, utilisable une seule fois."""
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE,
                                    related_name="codes_reinitialisation")
    code_hash = models.CharField(max_length=64)
    expire_le = models.DateTimeField()
    tentatives = models.PositiveSmallIntegerField(default=0)
    utilise = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["utilisateur", "-created_at"])]