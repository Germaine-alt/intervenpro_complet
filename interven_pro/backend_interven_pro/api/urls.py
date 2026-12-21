from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView
from .auth import ConnexionView
from .views_recherche import RechercheView
from .views import (
    AdresseClientViewSet, ClientViewSet, DevisPublicView, DevisViewSet, EntrepriseProfilView,
    EquipementViewSet, FacturePublicView, FactureViewSet, InscriptionView, InterventionViewSet,
    NotificationViewSet, PaiementViewSet, ServiceViewSet, TableauDeBordView, UtilisateurViewSet,
)
from .views_auth import (
    ChangerMotDePasseView, MonProfilView, MotDePasseOublieView, ReinitialiserMotDePasseUtilisateurView,
    ReinitialiserMotDePasseView,
)
from .views_pdf import (
    DevisPdfView, DevisPublicPdfView, FacturePdfView, FacturePublicPdfView, RapportPdfView,
    RecuPaiementPdfView,
)
from .views_appareils import AppareilPushView

from .views_super_admin import (
    SuperAdminEntrepriseActionView, SuperAdminEntrepriseListView, SuperAdminMoiView,
    SuperAdminPaiementListView, SuperAdminPlanListView, SuperAdminTableauDeBordView,
)

from .views_abonnement import (
    AbonnementView, FedaPayWebhookView, PayerAbonnementView, PlanPublicListView, VerifierPaiementView,
)

app_name = "api"

router = DefaultRouter()
router.register(r"clients", ClientViewSet, basename="client")
router.register(r"adresses", AdresseClientViewSet, basename="adresse")
router.register(r"equipements", EquipementViewSet, basename="equipement")
router.register(r"services", ServiceViewSet, basename="service")
router.register(r"interventions", InterventionViewSet, basename="intervention")
router.register(r"devis", DevisViewSet, basename="devis")
router.register(r"factures", FactureViewSet, basename="facture")
router.register(r"utilisateurs", UtilisateurViewSet, basename="utilisateur")
router.register(r"notifications", NotificationViewSet, basename="notification")
router.register(r"paiements", PaiementViewSet, basename="paiement")


urlpatterns = [
    # Authentification
    path("auth/inscription/", InscriptionView.as_view(), name="inscription"),
    path("auth/login/", ConnexionView.as_view(), name="login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="refresh"),
    path("auth/logout/", TokenBlacklistView.as_view(), name="logout"),
    path("auth/me/", MonProfilView.as_view(), name="mon_profil"),
    path("auth/mot-de-passe/changer/", ChangerMotDePasseView.as_view(), name="mot_de_passe_changer"),
    path("auth/mot-de-passe/oublie/", MotDePasseOublieView.as_view(), name="mot_de_passe_oublie"),
    path("auth/mot-de-passe/reinitialiser/", ReinitialiserMotDePasseView.as_view(),
         name="mot_de_passe_reinitialiser"),
    path("utilisateurs/<int:pk>/reinitialiser-mot-de-passe/", ReinitialiserMotDePasseUtilisateurView.as_view(),
         name="utilisateur_reinitialiser_mot_de_passe"),
    path("auth/appareils/", AppareilPushView.as_view(), name="appareils"),
    # Entreprise et tableau de bord
    path("entreprise/profil/", EntrepriseProfilView.as_view(), name="entreprise_profil"),
    path("tableau-de-bord/", TableauDeBordView.as_view(), name="tableau_de_bord"),

    # Recherche globale (barre de recherche du tableau de bord)
    path("recherche/", RechercheView.as_view(), name="recherche"),

    # Pages publiques (lien partagé au client, sans compte)
    path("public/devis/<str:token>/", DevisPublicView.as_view(), name="devis_public"),
    path("public/factures/<str:token>/", FacturePublicView.as_view(), name="facture_public"),
    path("public/devis/<str:token>/pdf/", DevisPublicPdfView.as_view(), name="devis_public_pdf"),
    path("public/factures/<str:token>/pdf/", FacturePublicPdfView.as_view(), name="facture_public_pdf"),

    # PDF (placés avant le router, qui ne connaît pas ces adresses)
    path("devis/<int:pk>/pdf/", DevisPdfView.as_view(), name="devis_pdf"),
    path("factures/<int:pk>/pdf/", FacturePdfView.as_view(), name="facture_pdf"),
    path("paiements/<int:pk>/recu-pdf/", RecuPaiementPdfView.as_view(), name="recu_pdf"),
    path("interventions/<int:pk>/rapport/pdf/", RapportPdfView.as_view(), name="rapport_pdf"),



    # Super admin (éditeur de la plateforme)
    path("super-admin/me/", SuperAdminMoiView.as_view(), name="super_admin_moi"),
    path("super-admin/tableau-de-bord/", SuperAdminTableauDeBordView.as_view(), name="super_admin_tableau_de_bord"),
    path("super-admin/entreprises/", SuperAdminEntrepriseListView.as_view(), name="super_admin_entreprises"),
    path("super-admin/entreprises/<int:pk>/<str:action>/", SuperAdminEntrepriseActionView.as_view(),
         name="super_admin_entreprise_action"),
    path("super-admin/plans/", SuperAdminPlanListView.as_view(), name="super_admin_plans"),
    path("super-admin/paiements/", SuperAdminPaiementListView.as_view(), name="super_admin_paiements"),
    

    # Abonnement et paiement FedaPay
    path("public/plans/", PlanPublicListView.as_view(), name="plans_publics"),
    path("abonnement/", AbonnementView.as_view(), name="abonnement"),
    path("abonnement/payer/", PayerAbonnementView.as_view(), name="abonnement_payer"),
    path("abonnement/verifier/", VerifierPaiementView.as_view(), name="abonnement_verifier"),
    path("webhooks/fedapay/", FedaPayWebhookView.as_view(), name="webhook_fedapay"),





    path("", include(router.urls)),
]