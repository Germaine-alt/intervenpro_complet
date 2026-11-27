"""
IntervenPro MVP — formulaires Django (app backend_interven_pro)

Tous les formulaires « métier » héritent de TenantFormMixin, qui :
  - exige `entreprise=` (et accepte `utilisateur=`) à la construction ;
  - limite chaque liste déroulante (client, technicien, service...) à l'entreprise ;
  - refuse l'enregistrement si l'abonnement est expiré/suspendu (lecture seule) ;
  - interdit de modifier l'objet d'une autre entreprise.

Utilisation dans une vue :
    form = ClientForm(request.POST or None,
                      entreprise=request.user.entreprise, utilisateur=request.user)
"""
from datetime import timedelta

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.forms import inlineformset_factory
from django.utils import timezone

from .models import (
    AdresseClient, Client, Devis, Entreprise, Equipement, Facture,
    HistoriqueStatutIntervention, Intervention, LigneDevis, LigneFacture, Paiement,
    PhotoIntervention, PieceUtilisee, PlanAbonnement, RapportIntervention, Service,
    Utilisateur, prochain_numero,
)

MAX_PHOTO_OCTETS = 5 * 1024 * 1024  # 5 Mo (les photos sont déjà compressées sur le téléphone)


# ---------------------------------------------------------------------
# Widgets et utilitaires
# ---------------------------------------------------------------------
class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%d")
        super().__init__(**kwargs)


class DateTimeInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%dT%H:%M")
        super().__init__(**kwargs)


def _appliquer_style(field):
    """Classes CSS génériques (compatibles Bootstrap, à adapter à votre design)."""
    css = "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
    actuel = field.widget.attrs.get("class", "")
    field.widget.attrs["class"] = f"{actuel} {css}".strip()


class TenantFormMixin:
    def __init__(self, *args, entreprise, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.entreprise = entreprise
        self.utilisateur = utilisateur

        instance = getattr(self, "instance", None)
        if instance is not None:
            if instance.pk and instance.entreprise_id != entreprise.pk:
                raise PermissionDenied("Cet objet appartient à une autre entreprise.")
            instance.entreprise = entreprise

        for field in self.fields.values():
            if isinstance(field, forms.ModelChoiceField):
                modele = field.queryset.model
                if any(f.name == "entreprise" for f in modele._meta.get_fields()):
                    field.queryset = field.queryset.filter(entreprise=entreprise)
            _appliquer_style(field)

    def clean(self):
        cleaned = super().clean()
        if self.entreprise.lecture_seule:
            raise ValidationError("Abonnement expiré ou suspendu : le compte est en lecture seule.")
        return cleaned


# ---------------------------------------------------------------------
# Connexion, inscription, profil de l'entreprise
# ---------------------------------------------------------------------
class ConnexionForm(AuthenticationForm):
    username = forms.CharField(
        label="Téléphone ou e-mail",
        widget=forms.TextInput(attrs={"autofocus": True}),
    )
    error_messages = {
        "invalid_login": "Identifiant ou mot de passe incorrect.",
        "inactive": "Ce compte est désactivé.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].label = "Mot de passe"
        for field in self.fields.values():
            _appliquer_style(field)


class InscriptionEntrepriseForm(forms.Form):
    """Inscription d'une entreprise + création du compte gérant (période d'essai)."""
    nom_entreprise = forms.CharField(label="Nom de l'entreprise", max_length=150)
    secteur = forms.CharField(label="Secteur", max_length=100, initial="climatisation_froid")
    telephone = forms.CharField(label="Téléphone de l'entreprise", max_length=30)
    email = forms.EmailField(label="E-mail de l'entreprise")
    ville = forms.CharField(label="Ville", max_length=100, required=False)

    gerant_nom = forms.CharField(label="Nom du gérant", max_length=100)
    gerant_prenom = forms.CharField(label="Prénom du gérant", max_length=100, required=False)
    identifiant = forms.CharField(label="Identifiant de connexion (téléphone ou e-mail)", max_length=150)
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            _appliquer_style(field)

    def clean_identifiant(self):
        identifiant = self.cleaned_data["identifiant"].strip()
        if Utilisateur.objects.filter(identifiant=identifiant).exists():
            raise ValidationError("Cet identifiant est déjà utilisé.")
        return identifiant

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
            else:
                try:
                    password_validation.validate_password(p1)
                except ValidationError as e:
                    self.add_error("password1", e)
        return cleaned

    @transaction.atomic
    def save(self):
        c = self.cleaned_data
        plan = PlanAbonnement.objects.filter(actif=True).first()
        jours_essai = plan.duree_essai_jours if plan else 14
        entreprise = Entreprise.objects.create(
            nom=c["nom_entreprise"], secteur=c["secteur"], telephone=c["telephone"],
            email=c["email"], ville=c["ville"], statut=Entreprise.Statut.ESSAI,
            date_fin_essai=timezone.localdate() + timedelta(days=jours_essai),
        )
        identifiant = c["identifiant"]
        contact = {"email": identifiant} if "@" in identifiant else {"telephone": identifiant}
        gerant = Utilisateur.objects.create_user(
            identifiant=identifiant, password=c["password1"], nom=c["gerant_nom"],
            prenom=c["gerant_prenom"], role=Utilisateur.Role.GERANT, entreprise=entreprise,
            **contact,
        )
        return entreprise, gerant


class EntrepriseProfilForm(forms.ModelForm):
    """Paramètres de l'entreprise (gérant uniquement)."""

    class Meta:
        model = Entreprise
        fields = ["nom", "secteur", "telephone", "email", "ville", "adresse", "logo",
                  "numero_fiscal", "mentions_facture", "conditions_prestation"]
        widgets = {
            "adresse": forms.Textarea(attrs={"rows": 2}),
            "mentions_facture": forms.Textarea(attrs={"rows": 3}),
            "conditions_prestation": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            _appliquer_style(field)

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.lecture_seule:
            raise ValidationError("Abonnement expiré ou suspendu : le compte est en lecture seule.")
        return cleaned


class UtilisateurEntrepriseForm(TenantFormMixin, forms.ModelForm):
    """Création/modification d'une secrétaire ou d'un technicien par le gérant."""
    ROLES_AUTORISES = (Utilisateur.Role.SECRETAIRE, Utilisateur.Role.TECHNICIEN)

    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput, required=False)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput, required=False)

    class Meta:
        model = Utilisateur
        fields = ["identifiant", "nom", "prenom", "telephone", "email", "role", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.role not in self.ROLES_AUTORISES:
            raise PermissionDenied("Ce formulaire ne gère que les secrétaires et les techniciens.")
        self.fields["role"].choices = [c for c in Utilisateur.Role.choices if c[0] in self.ROLES_AUTORISES]

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if not self.instance.pk and not p1:
            self.add_error("password1", "Le mot de passe est obligatoire à la création.")
        if p1 or p2:
            if p1 != p2:
                self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
            else:
                try:
                    password_validation.validate_password(p1, self.instance)
                except ValidationError as e:
                    self.add_error("password1", e)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


# ---------------------------------------------------------------------
# Clients, adresses, équipements, services
# ---------------------------------------------------------------------
class ClientForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = Client
        fields = ["nom", "type", "telephone", "whatsapp", "email", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def clean_telephone(self):
        tel = self.cleaned_data["telephone"].strip()
        doublon = Client.objects.pour(self.entreprise).filter(telephone=tel).exclude(pk=self.instance.pk).first()
        if doublon:
            raise ValidationError(f"Ce numéro existe déjà : fiche « {doublon.nom} ».")
        return tel


class AdresseClientForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = AdresseClient
        fields = ["libelle", "adresse", "quartier", "ville", "latitude", "longitude", "principale"]
        widgets = {"adresse": forms.Textarea(attrs={"rows": 2})}


AdresseClientFormSet = inlineformset_factory(
    Client, AdresseClient, form=AdresseClientForm, extra=1, can_delete=True)
# Usage : AdresseClientFormSet(request.POST or None, instance=client,
#                              form_kwargs={"entreprise": entreprise, "utilisateur": user})


class EquipementForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = Equipement
        fields = ["client", "adresse", "type", "marque", "modele", "numero_serie",
                  "emplacement", "date_installation"]
        widgets = {"date_installation": DateInput()}

    def clean(self):
        cleaned = super().clean()
        client, adresse = cleaned.get("client"), cleaned.get("adresse")
        if client and adresse and adresse.client_id != client.id:
            self.add_error("adresse", "Cette adresse n'appartient pas à ce client.")
        return cleaned


class ServiceForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = Service
        fields = ["nom", "description", "prix_indicatif", "actif"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def clean_nom(self):
        nom = self.cleaned_data["nom"].strip()
        if Service.objects.pour(self.entreprise).filter(nom=nom).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ce service existe déjà dans votre catalogue.")
        return nom


# ---------------------------------------------------------------------
# Interventions
# ---------------------------------------------------------------------
class InterventionForm(TenantFormMixin, forms.ModelForm):
    """Création/modification d'une demande ou intervention (secrétaire, gérant).

    Après is_valid(), `form.avertissements` contient d'éventuels conflits de planning
    (avertissement seulement, pas de blocage). save() enregistre toujours : numéro
    automatique, statut « planifiée » si technicien + date, historique du statut."""

    class Meta:
        model = Intervention
        fields = ["client", "equipement", "adresse", "service", "description_probleme",
                  "priorite", "date_prevue", "duree_prevue_min", "technicien"]
        widgets = {
            "description_probleme": forms.Textarea(attrs={"rows": 3}),
            "date_prevue": DateTimeInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.avertissements = []
        self._statut_initial = self.instance.statut
        self.fields["date_prevue"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.fields["technicien"].queryset = self.fields["technicien"].queryset.filter(
            role=Utilisateur.Role.TECHNICIEN, is_active=True)

    def clean(self):
        cleaned = super().clean()
        S = Intervention.Statut
        if self.instance.pk and self.instance.statut in (S.TERMINEE, S.VALIDEE, S.ANNULEE):
            raise ValidationError("Une intervention terminée, validée ou annulée ne peut plus être modifiée.")

        client = cleaned.get("client")
        if client:
            equipement, adresse = cleaned.get("equipement"), cleaned.get("adresse")
            if equipement and equipement.client_id != client.id:
                self.add_error("equipement", "Cet équipement n'appartient pas à ce client.")
            if adresse and adresse.client_id != client.id:
                self.add_error("adresse", "Cette adresse n'appartient pas à ce client.")

        technicien, debut = cleaned.get("technicien"), cleaned.get("date_prevue")
        if technicien and debut:
            fenetre = timedelta(minutes=cleaned.get("duree_prevue_min") or 60)
            conflits = (Intervention.objects.pour(self.entreprise)
                        .filter(technicien=technicien, statut__in=[S.PLANIFIEE, S.EN_COURS],
                                date_prevue__gt=debut - fenetre, date_prevue__lt=debut + fenetre)
                        .exclude(pk=self.instance.pk))
            for autre in conflits:
                self.avertissements.append(
                    f"{technicien} a déjà l'intervention {autre.numero} sur ce créneau.")
        return cleaned

    def save(self, commit=True):  # enregistre toujours (numéro + historique dans la même transaction)
        interv = super().save(commit=False)
        creation = interv.pk is None
        if creation:
            if self.utilisateur is None:
                raise ValueError("`utilisateur=` est obligatoire pour créer une intervention.")
            interv.cree_par = self.utilisateur
        if interv.technicien_id and interv.date_prevue and interv.statut == Intervention.Statut.NOUVELLE:
            interv.statut = Intervention.Statut.PLANIFIEE

        with transaction.atomic():
            if creation:
                interv.numero = prochain_numero(self.entreprise, "intervention")
            interv.save()
            if creation or interv.statut != self._statut_initial:
                HistoriqueStatutIntervention.objects.create(
                    entreprise=self.entreprise, intervention=interv,
                    ancien_statut="" if creation else self._statut_initial,
                    nouveau_statut=interv.statut, utilisateur=self.utilisateur)
        return interv


class AnnulationInterventionForm(forms.Form):
    """Toute annulation doit avoir un motif."""
    motif = forms.CharField(label="Motif d'annulation", widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, intervention, **kwargs):
        super().__init__(*args, **kwargs)
        self.intervention = intervention
        _appliquer_style(self.fields["motif"])

    def clean(self):
        cleaned = super().clean()
        if self.intervention.statut in (Intervention.Statut.VALIDEE, Intervention.Statut.ANNULEE):
            raise ValidationError("Cette intervention ne peut plus être annulée.")
        return cleaned

    @transaction.atomic
    def save(self, utilisateur):
        interv, motif = self.intervention, self.cleaned_data["motif"]
        ancien = interv.statut
        interv.statut = Intervention.Statut.ANNULEE
        interv.motif_annulation = motif
        interv.save(update_fields=["statut", "motif_annulation", "updated_at"])
        HistoriqueStatutIntervention.objects.create(
            entreprise=interv.entreprise, intervention=interv, ancien_statut=ancien,
            nouveau_statut=interv.statut, utilisateur=utilisateur, commentaire=motif)
        return interv


# ---------------------------------------------------------------------
# Rapport d'intervention (pièces et photos)
# ---------------------------------------------------------------------
class RapportInterventionForm(TenantFormMixin, forms.ModelForm):
    """Rapport rédigé par le technicien. Avec « soumettre » coché : rapport soumis et
    intervention passée à « terminée »."""
    soumettre = forms.BooleanField(label="Soumettre le rapport", required=False)

    class Meta:
        model = RapportIntervention
        fields = ["diagnostic", "travaux_realises", "observations", "signature"]
        widgets = {f: forms.Textarea(attrs={"rows": 3})
                   for f in ("diagnostic", "travaux_realises", "observations")}

    def __init__(self, *args, intervention, **kwargs):
        self.intervention = intervention
        if "instance" not in kwargs:
            kwargs["instance"] = getattr(intervention, "rapport", None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        S = Intervention.Statut
        if self.intervention.statut not in (S.EN_COURS, S.TERMINEE):
            raise ValidationError("Le rapport se remplit sur une intervention en cours ou terminée.")
        u = self.utilisateur
        if u and u.role == Utilisateur.Role.TECHNICIEN and self.intervention.technicien_id != u.id:
            raise PermissionDenied("Cette mission ne vous est pas affectée.")
        return cleaned

    def save(self, commit=True):
        rapport = super().save(commit=False)
        maintenant = timezone.now()
        with transaction.atomic():
            if not rapport.pk:
                rapport.intervention = self.intervention
                rapport.technicien = self.utilisateur
                rapport.redige_le = maintenant
            if self.cleaned_data.get("soumettre") and not rapport.soumis_le:
                rapport.soumis_le = maintenant
                interv = self.intervention
                if interv.statut != Intervention.Statut.TERMINEE:
                    ancien = interv.statut
                    interv.statut = Intervention.Statut.TERMINEE
                    interv.fin_le = interv.fin_le or maintenant
                    interv.save(update_fields=["statut", "fin_le", "updated_at"])
                    HistoriqueStatutIntervention.objects.create(
                        entreprise=self.entreprise, intervention=interv, ancien_statut=ancien,
                        nouveau_statut=interv.statut, utilisateur=self.utilisateur)
            rapport.save()
        return rapport


class PieceTechnicienForm(TenantFormMixin, forms.ModelForm):
    """Pièces vues par le technicien : jamais de prix."""
    class Meta:
        model = PieceUtilisee
        fields = ["designation", "quantite"]


class PieceGestionForm(TenantFormMixin, forms.ModelForm):
    """Pièces vues par la secrétaire / le gérant : avec le prix unitaire."""
    class Meta:
        model = PieceUtilisee
        fields = ["designation", "quantite", "prix_unitaire"]


PieceTechnicienFormSet = inlineformset_factory(
    RapportIntervention, PieceUtilisee, form=PieceTechnicienForm, extra=1, can_delete=True)
PieceGestionFormSet = inlineformset_factory(
    RapportIntervention, PieceUtilisee, form=PieceGestionForm, extra=1, can_delete=True)


class PhotoInterventionForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = PhotoIntervention
        fields = ["type", "fichier", "legende"]

    def clean_fichier(self):
        fichier = self.cleaned_data.get("fichier")
        if fichier and fichier.size > MAX_PHOTO_OCTETS:
            raise ValidationError("Photo trop lourde (5 Mo maximum).")
        return fichier

    def save(self, commit=True):
        photo = super().save(commit=False)
        if photo.fichier:
            photo.taille_octets = photo.fichier.size
        if commit:
            photo.save()
        return photo


PhotoFormSet = inlineformset_factory(
    RapportIntervention, PhotoIntervention, form=PhotoInterventionForm, extra=1, can_delete=True)


# ---------------------------------------------------------------------
# Lignes (devis et factures)
# ---------------------------------------------------------------------
class LigneFormBase(TenantFormMixin, forms.ModelForm):
    class Meta:
        fields = ["service", "designation", "quantite", "prix_unitaire", "remise_pct", "ordre"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Pré-remplis depuis le service choisi s'ils sont vides
        self.fields["designation"].required = False
        self.fields["prix_unitaire"].required = False

    def clean_quantite(self):
        q = self.cleaned_data["quantite"]
        if q <= 0:
            raise ValidationError("La quantité doit être supérieure à 0.")
        return q

    def clean_remise_pct(self):
        r = self.cleaned_data["remise_pct"]
        if not 0 <= r <= 100:
            raise ValidationError("La remise doit être comprise entre 0 et 100 %.")
        return r

    def clean(self):
        cleaned = super().clean()
        service = cleaned.get("service")
        if not cleaned.get("designation"):
            if service:
                cleaned["designation"] = service.nom
            else:
                self.add_error("designation", "Indiquez un service ou une désignation.")
        if cleaned.get("prix_unitaire") is None:
            if service and service.prix_indicatif is not None:
                cleaned["prix_unitaire"] = service.prix_indicatif
            else:
                self.add_error("prix_unitaire", "Indiquez un prix unitaire.")
        return cleaned


class LigneDevisForm(LigneFormBase):
    class Meta(LigneFormBase.Meta):
        model = LigneDevis


class LigneFactureForm(LigneFormBase):
    class Meta(LigneFormBase.Meta):
        model = LigneFacture


LigneDevisFormSet = inlineformset_factory(
    Devis, LigneDevis, form=LigneDevisForm, extra=1, can_delete=True)
LigneFactureFormSet = inlineformset_factory(
    Facture, LigneFacture, form=LigneFactureForm, extra=1, can_delete=True)


# ---------------------------------------------------------------------
# Devis
# ---------------------------------------------------------------------
class DevisForm(TenantFormMixin, forms.ModelForm):
    class Meta:
        model = Devis
        fields = ["client", "intervention", "statut", "date_validite", "conditions"]
        widgets = {"date_validite": DateInput(), "conditions": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        cleaned = super().clean()
        client, interv = cleaned.get("client"), cleaned.get("intervention")
        if client and interv and interv.client_id != client.id:
            self.add_error("intervention", "Cette intervention concerne un autre client.")
        return cleaned

    def save(self, commit=True):  # enregistre toujours (numéro automatique)
        devis = super().save(commit=False)
        with transaction.atomic():
            if not devis.pk:
                if self.utilisateur is None:
                    raise ValueError("`utilisateur=` est obligatoire pour créer un devis.")
                devis.cree_par = self.utilisateur
                devis.numero = prochain_numero(self.entreprise, "devis")
                devis.date_emission = timezone.localdate()
                if not devis.conditions and self.entreprise.conditions_prestation:
                    devis.conditions = self.entreprise.conditions_prestation
            devis.save()
        return devis


@transaction.atomic
def enregistrer_devis(form, formset):
    """Enregistre le devis, ses lignes, puis recalcule le total.
    À appeler quand form.is_valid() et formset.is_valid()."""
    devis = form.save()
    formset.instance = devis
    formset.save()
    devis.recalculer_total()
    return devis


# ---------------------------------------------------------------------
# Factures et paiements
# ---------------------------------------------------------------------
class FactureForm(TenantFormMixin, forms.ModelForm):
    """Brouillon de facture. Une facture émise ne peut plus être modifiée :
    on l'annule et on en crée une nouvelle."""

    class Meta:
        model = Facture
        fields = ["client", "intervention", "devis", "date_echeance"]
        widgets = {"date_echeance": DateInput()}

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.statut != Facture.Statut.BROUILLON:
            raise ValidationError(
                "Une facture émise ne peut plus être modifiée : annulez-la puis créez-en une nouvelle.")
        client, interv, devis = cleaned.get("client"), cleaned.get("intervention"), cleaned.get("devis")
        if client and interv and interv.client_id != client.id:
            self.add_error("intervention", "Cette intervention concerne un autre client.")
        if client and devis and devis.client_id != client.id:
            self.add_error("devis", "Ce devis concerne un autre client.")
        return cleaned

    def save(self, commit=True):
        facture = super().save(commit=False)
        if not facture.pk:
            if self.utilisateur is None:
                raise ValueError("`utilisateur=` est obligatoire pour créer une facture.")
            facture.cree_par = self.utilisateur
        facture.save()
        return facture


@transaction.atomic
def enregistrer_facture(form, formset):
    """Enregistre le brouillon de facture et ses lignes, puis recalcule le total."""
    facture = form.save()
    if facture.statut != Facture.Statut.BROUILLON:
        raise ValidationError("Une facture émise ne peut plus être modifiée.")
    formset.instance = facture
    formset.save()
    facture.montant_total = sum(l.total_ligne for l in facture.lignes.all())
    facture.save(update_fields=["montant_total", "updated_at"])
    return facture


@transaction.atomic
def facture_depuis_devis(devis, utilisateur):
    """Un devis accepté devient une facture brouillon en un clic (lignes copiées, modifiables)."""
    if devis.statut != Devis.Statut.ACCEPTE:
        raise ValidationError("Seul un devis accepté peut être transformé en facture.")
    facture = Facture.objects.create(
        entreprise=devis.entreprise, client=devis.client, intervention=devis.intervention,
        devis=devis, cree_par=utilisateur)
    for l in devis.lignes.all():
        LigneFacture.objects.create(
            entreprise=devis.entreprise, facture=facture, service=l.service,
            designation=l.designation, quantite=l.quantite, prix_unitaire=l.prix_unitaire,
            remise_pct=l.remise_pct, ordre=l.ordre)
    facture.montant_total = sum(l.total_ligne for l in facture.lignes.all())
    facture.save(update_fields=["montant_total", "updated_at"])
    return facture


class PaiementForm(TenantFormMixin, forms.ModelForm):
    """Paiement manuel d'une facture. Si le montant dépasse le solde, il faut cocher la confirmation."""
    confirmer_depassement = forms.BooleanField(
        label="Je confirme que le montant dépasse le solde restant", required=False)

    class Meta:
        model = Paiement
        fields = ["montant", "mode", "date_paiement", "reference"]
        widgets = {"date_paiement": DateInput()}

    def __init__(self, *args, facture, **kwargs):
        self.facture = facture
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        if self.facture.statut not in (Facture.Statut.EMISE, Facture.Statut.PAYEE_PARTIELLEMENT):
            raise ValidationError("Cette facture n'accepte pas de paiement (brouillon, payée ou annulée).")
        montant = cleaned.get("montant")
        if montant and montant > self.facture.solde and not cleaned.get("confirmer_depassement"):
            self.add_error(
                "confirmer_depassement",
                f"Le montant dépasse le solde restant ({self.facture.solde} FCFA) : cochez pour confirmer.")
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        paiement = super().save(commit=False)
        paiement.facture = self.facture
        paiement.enregistre_par = self.utilisateur
        paiement.save()
        self.facture.enregistrer_paiement_total()
        return paiement