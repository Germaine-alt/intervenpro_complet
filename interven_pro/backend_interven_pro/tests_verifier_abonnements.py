"""
Tests de la tâche quotidienne `verifier_abonnements` (expiration + rappels J-7/J-3/J-1).

Lancer : python manage.py test backend_interven_pro.tests_verifier_abonnements
"""
from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from backend_interven_pro.models import Entreprise, JournalAudit, Notification, Utilisateur

E = Entreprise.Statut


class VerifierAbonnementsTest(TestCase):
    def setUp(self):
        self.aujourdhui = timezone.localdate()

    def _entreprise(self, statut=E.ESSAI, fin_essai=None, fin_abo=None, nom="Froid Test"):
        ent = Entreprise.objects.create(
            nom=nom, telephone="90000001", email="contact@froid-test.tg",
            statut=statut, date_fin_essai=fin_essai, date_fin_abonnement=fin_abo)
        self.gerant = Utilisateur.objects.create_user(
            identifiant=f"gerant-{ent.pk}@froid-test.tg", password="Motdepasse-2026!", nom="Mensah",
            role=Utilisateur.Role.GERANT, entreprise=ent, email=f"gerant-{ent.pk}@froid-test.tg")
        return ent

    def _lancer(self, *args):
        call_command("verifier_abonnements", *args, stdout=StringIO())

    # --- Expiration -------------------------------------------------------
    def test_essai_termine_passe_en_expire_et_previent_le_gerant(self):
        ent = self._entreprise(fin_essai=self.aujourdhui - timedelta(days=1))
        self._lancer()

        ent.refresh_from_db()
        self.assertEqual(ent.statut, E.EXPIRE)
        self.assertTrue(ent.lecture_seule)
        self.assertEqual(Notification.objects.filter(utilisateur=self.gerant, type_objet="abonnement").count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.gerant.email])
        self.assertTrue(JournalAudit.objects.filter(entreprise=ent, action="expiration_abonnement").exists())

    def test_abonnement_termine_passe_en_expire(self):
        ent = self._entreprise(statut=E.ACTIF, fin_abo=self.aujourdhui - timedelta(days=2))
        self._lancer()
        ent.refresh_from_db()
        self.assertEqual(ent.statut, E.EXPIRE)

    def test_la_date_du_jour_n_est_pas_encore_expiree(self):
        ent = self._entreprise(fin_essai=self.aujourdhui)
        self._lancer()
        ent.refresh_from_db()
        self.assertEqual(ent.statut, E.ESSAI)

    def test_un_compte_suspendu_n_est_jamais_touche(self):
        ent = self._entreprise(statut=E.SUSPENDU, fin_essai=self.aujourdhui - timedelta(days=5))
        self._lancer()
        ent.refresh_from_db()
        self.assertEqual(ent.statut, E.SUSPENDU)
        self.assertEqual(len(mail.outbox), 0)

    def test_relancer_la_commande_n_envoie_rien_en_double(self):
        self._entreprise(fin_essai=self.aujourdhui - timedelta(days=1))
        self._lancer()
        self._lancer()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Notification.objects.count(), 1)

    # --- Rappels ----------------------------------------------------------
    def test_pas_de_rappel_a_plus_de_7_jours(self):
        self._entreprise(fin_essai=self.aujourdhui + timedelta(days=10))
        self._lancer()
        self.assertEqual(len(mail.outbox), 0)

    def test_rappels_aux_seuils_7_3_et_1_une_seule_fois_chacun(self):
        ent = self._entreprise(fin_essai=self.aujourdhui + timedelta(days=7))

        for jours_avant in (7, 3, 1):
            # On « avance dans le temps » en reculant la date de fin.
            Entreprise.objects.filter(pk=ent.pk).update(date_fin_essai=self.aujourdhui + timedelta(days=jours_avant))
            self._lancer()
            self._lancer()  # deuxième passage le même jour : rien de plus
        self.assertEqual(len(mail.outbox), 3)
        self.assertEqual(
            JournalAudit.objects.filter(entreprise=ent, action="rappel_abonnement").count(), 3)

    def test_rappel_le_dernier_jour(self):
        self._entreprise(fin_essai=self.aujourdhui)
        self._lancer()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("aujourd'hui", mail.outbox[0].subject)

    def test_rappel_pour_un_abonnement_actif(self):
        self._entreprise(statut=E.ACTIF, fin_abo=self.aujourdhui + timedelta(days=3))
        self._lancer()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("abonnement", mail.outbox[0].subject.lower())

    # --- Simulation -------------------------------------------------------
    def test_dry_run_ne_modifie_rien(self):
        ent = self._entreprise(fin_essai=self.aujourdhui - timedelta(days=1))
        self._lancer("--dry-run")
        ent.refresh_from_db()
        self.assertEqual(ent.statut, E.ESSAI)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Notification.objects.count(), 0)
