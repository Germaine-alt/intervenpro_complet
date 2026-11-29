from django.test import TestCase

# Create your tests here.
"""
IntervenPro — tests de l'API.

Ils protègent les règles qu'il ne faut jamais casser :
  1. isolation : une entreprise ne voit et ne touche jamais les données d'une autre ;
  2. prix : le technicien ne voit jamais un prix ;
  3. lecture seule : abonnement expiré ou suspendu = aucune écriture ;
  4. suppression : un historique ne provoque pas d'erreur 500 ;
  5. synchro hors-ligne (?modifie_depuis=) et dernière connexion.

Lancer : python manage.py test backend_interven_pro
"""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from backend_interven_pro.models import (
    Client, Devis, Entreprise, Facture, Intervention, Paiement, PieceUtilisee,
    RapportIntervention, Service, Utilisateur,
)

R = Utilisateur.Role
S = Intervention.Statut
MOT_DE_PASSE = "Motdepasse-2026!"


def cles(donnees):
    """Toutes les clés d'un JSON (dictionnaires et listes imbriqués)."""
    if isinstance(donnees, dict):
        for cle, valeur in donnees.items():
            yield cle
            yield from cles(valeur)
    elif isinstance(donnees, list):
        for element in donnees:
            yield from cles(element)


def liste(reponse):
    """Contenu d'une liste, paginée ou non."""
    donnees = reponse.json()
    return donnees["results"] if isinstance(donnees, dict) and "results" in donnees else donnees


class BaseApiTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        aujourdhui = timezone.localdate()
        cls.ent_a = Entreprise.objects.create(
            nom="Froid A", telephone="90000001", email="a@test.tg",
            statut=Entreprise.Statut.ACTIF, date_fin_abonnement=aujourdhui + timedelta(days=30))
        cls.ent_b = Entreprise.objects.create(
            nom="Froid B", telephone="90000002", email="b@test.tg",
            statut=Entreprise.Statut.ACTIF, date_fin_abonnement=aujourdhui + timedelta(days=30))

        def utilisateur(identifiant, role, entreprise):
            return Utilisateur.objects.create_user(
                identifiant, MOT_DE_PASSE, nom=identifiant, role=role, entreprise=entreprise)

        cls.gerant_a = utilisateur("gerant_a", R.GERANT, cls.ent_a)
        cls.secretaire_a = utilisateur("secretaire_a", R.SECRETAIRE, cls.ent_a)
        cls.tech_a = utilisateur("tech_a", R.TECHNICIEN, cls.ent_a)
        cls.tech_a2 = utilisateur("tech_a2", R.TECHNICIEN, cls.ent_a)
        cls.gerant_b = utilisateur("gerant_b", R.GERANT, cls.ent_b)
        cls.super_admin = Utilisateur.objects.create_superuser("root", MOT_DE_PASSE, nom="Root")

        cls.client_a = Client.objects.create(entreprise=cls.ent_a, nom="Client A", telephone="91000001")
        cls.client_b = Client.objects.create(entreprise=cls.ent_b, nom="Client B", telephone="91000002")
        cls.service_a = Service.objects.create(entreprise=cls.ent_a, nom="Entretien", prix_indicatif=15000)

        cls.interv_a = cls.nouvelle_intervention(cls.ent_a, cls.client_a, cls.gerant_a, "INT-A-1",
                                                 technicien=cls.tech_a, statut=S.PLANIFIEE)
        cls.interv_a_autre_tech = cls.nouvelle_intervention(cls.ent_a, cls.client_a, cls.gerant_a, "INT-A-2",
                                                            technicien=cls.tech_a2, statut=S.PLANIFIEE)
        cls.interv_b = cls.nouvelle_intervention(cls.ent_b, cls.client_b, cls.gerant_b, "INT-B-1")

        cls.devis_a = Devis.objects.create(entreprise=cls.ent_a, numero="DEV-A-1", client=cls.client_a,
                                           cree_par=cls.gerant_a, montant_total=50000)
        cls.facture_a = Facture.objects.create(entreprise=cls.ent_a, client=cls.client_a,
                                               cree_par=cls.gerant_a, montant_total=50000)

        # Un rapport avec une pièce chiffrée (le prix existe en base, il ne doit jamais sortir pour le technicien)
        rapport = RapportIntervention.objects.create(
            entreprise=cls.ent_a, intervention=cls.interv_a, technicien=cls.tech_a,
            diagnostic="Fuite de gaz", redige_le=timezone.now(), soumis_le=timezone.now())
        PieceUtilisee.objects.create(entreprise=cls.ent_a, rapport=rapport, designation="Gaz R32",
                                     quantite=1, prix_unitaire=12345)

    @staticmethod
    def nouvelle_intervention(entreprise, client, createur, numero, **extra):
        return Intervention.objects.create(
            entreprise=entreprise, client=client, cree_par=createur, numero=numero, **extra)

    def connecter(self, utilisateur):
        # Rechargé depuis la base : en production le JWT charge l'utilisateur (et son entreprise) à chaque
        # requête ; l'instance de setUpTestData garderait un statut d'abonnement périmé.
        self.client.force_authenticate(Utilisateur.objects.select_related("entreprise").get(pk=utilisateur.pk))

    # raccourcis d'URL
    def url(self, nom, **kw):
        return reverse(f"api:{nom}", kwargs=kw)


# ---------------------------------------------------------------------
# 1. Isolation entre entreprises
# ---------------------------------------------------------------------
class IsolationEntreprisesTests(BaseApiTest):
    def test_la_liste_ne_contient_que_mes_clients(self):
        self.connecter(self.gerant_b)
        noms = [c["nom"] for c in liste(self.client.get(self.url("client-list")))]
        self.assertEqual(noms, ["Client B"])

    def test_detail_modification_suppression_d_un_client_etranger_donnent_404(self):
        self.connecter(self.gerant_b)
        url = self.url("client-detail", pk=self.client_a.pk)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"nom": "Piraté"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.client_a.refresh_from_db()
        self.assertEqual(self.client_a.nom, "Client A")

    def test_les_interventions_devis_factures_etrangers_sont_invisibles(self):
        self.connecter(self.gerant_b)
        self.assertEqual(self.client.get(self.url("intervention-detail", pk=self.interv_a.pk)).status_code, 404)
        self.assertEqual(self.client.get(self.url("devis-detail", pk=self.devis_a.pk)).status_code, 404)
        self.assertEqual(self.client.get(self.url("facture-detail", pk=self.facture_a.pk)).status_code, 404)
        self.assertEqual([i["numero"] for i in liste(self.client.get(self.url("intervention-list")))],
                         ["INT-B-1"])

    def test_impossible_de_creer_une_intervention_pour_le_client_d_une_autre_entreprise(self):
        self.connecter(self.gerant_b)
        reponse = self.client.post(self.url("intervention-list"),
                                   {"client": self.client_a.pk, "description_probleme": "x"}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(Intervention.objects.filter(entreprise=self.ent_b, client=self.client_a).exists())

    def test_les_pdf_d_une_autre_entreprise_donnent_404(self):
        self.connecter(self.gerant_b)
        self.assertEqual(self.client.get(self.url("devis_pdf", pk=self.devis_a.pk)).status_code, 404)
        self.assertEqual(self.client.get(self.url("facture_pdf", pk=self.facture_a.pk)).status_code, 404)
        self.assertEqual(self.client.get(self.url("rapport_pdf", pk=self.interv_a.pk)).status_code, 404)

    def test_le_gerant_ne_voit_pas_les_utilisateurs_d_une_autre_entreprise(self):
        self.connecter(self.gerant_b)
        identifiants = [u["identifiant"] for u in liste(self.client.get(self.url("utilisateur-list")))]
        self.assertNotIn("tech_a", identifiants)

    def test_le_super_admin_est_refuse_partout_dans_l_api(self):
        self.connecter(self.super_admin)
        self.assertEqual(self.client.get(self.url("client-list")).status_code, 403)
        self.assertEqual(self.client.get(self.url("mon_profil")).status_code, 403)

    def test_sans_authentification_401(self):
        self.assertEqual(self.client.get(self.url("client-list")).status_code, 401)


# ---------------------------------------------------------------------
# 2. Le technicien ne voit jamais un prix
# ---------------------------------------------------------------------
class PrixInvisiblesAuTechnicienTests(BaseApiTest):
    MOTS_INTERDITS = ("prix", "montant", "total", "tarif")

    def assertSansPrix(self, donnees):
        for cle in cles(donnees):
            for mot in self.MOTS_INTERDITS:
                self.assertNotIn(mot, cle.lower(), f"Clé « {cle} » exposée au technicien")

    def test_detail_d_une_mission_sans_prix(self):
        self.connecter(self.tech_a)
        reponse = self.client.get(self.url("intervention-detail", pk=self.interv_a.pk))
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["rapport"]["pieces"][0]["designation"], "Gaz R32")
        self.assertSansPrix(donnees)
        self.assertNotIn("12345", reponse.content.decode())

    def test_liste_des_missions_sans_prix(self):
        self.connecter(self.tech_a)
        reponse = self.client.get(self.url("intervention-list"))
        self.assertEqual(reponse.status_code, 200)
        self.assertSansPrix(liste(reponse))

    def test_le_gestionnaire_voit_bien_le_prix_des_pieces(self):
        self.connecter(self.gerant_a)
        reponse = self.client.get(self.url("intervention-detail", pk=self.interv_a.pk))
        self.assertEqual(reponse.json()["rapport"]["pieces"][0]["prix_unitaire"], 12345)

    def test_le_technicien_ne_voit_que_ses_missions(self):
        self.connecter(self.tech_a)
        numeros = [i["numero"] for i in liste(self.client.get(self.url("intervention-list")))]
        self.assertEqual(numeros, ["INT-A-1"])
        reponse = self.client.get(self.url("intervention-detail", pk=self.interv_a_autre_tech.pk))
        self.assertEqual(reponse.status_code, 404)

    def test_la_reponse_a_l_envoi_d_un_rapport_ne_contient_pas_de_prix(self):
        mission = self.nouvelle_intervention(self.ent_a, self.client_a, self.gerant_a, "INT-A-3",
                                             technicien=self.tech_a, statut=S.EN_COURS)
        self.connecter(self.tech_a)
        reponse = self.client.post(
            self.url("intervention-rapport", pk=mission.pk),
            {"diagnostic": "Filtre bouché", "pieces": [{"designation": "Filtre", "quantite": "1"}]},
            format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertSansPrix(reponse.json())

    def test_le_nom_du_signataire_est_enregistre_a_part_des_observations(self):
        mission = self.nouvelle_intervention(self.ent_a, self.client_a, self.gerant_a, "INT-A-4",
                                             technicien=self.tech_a, statut=S.EN_COURS)
        self.connecter(self.tech_a)
        reponse = self.client.post(
            self.url("intervention-rapport", pk=mission.pk),
            {"diagnostic": "RAS", "observations": "Tout est OK", "nom_signataire": "Kodjo Mensah"},
            format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        donnees = reponse.json()
        self.assertEqual(donnees["nom_signataire"], "Kodjo Mensah")
        self.assertEqual(donnees["observations"], "Tout est OK")
        # un renvoi sans le champ (ex. soumission) ne l'efface pas
        reponse = self.client.post(
            self.url("intervention-rapport", pk=mission.pk),
            {"uuid_client": donnees["uuid_client"], "soumettre": True}, format="json")
        self.assertEqual(reponse.json()["nom_signataire"], "Kodjo Mensah")

    def test_pas_d_acces_aux_devis_factures_services_clients(self):
        self.connecter(self.tech_a)
        for nom in ("devis-list", "facture-list", "service-list", "client-list"):
            self.assertEqual(self.client.get(self.url(nom)).status_code, 403, nom)
        self.assertEqual(self.client.get(self.url("devis_pdf", pk=self.devis_a.pk)).status_code, 403)
        self.assertEqual(self.client.get(self.url("facture_pdf", pk=self.facture_a.pk)).status_code, 403)

    def test_rapport_pdf_seulement_pour_le_technicien_assigne(self):
        self.connecter(self.tech_a2)
        self.assertEqual(self.client.get(self.url("rapport_pdf", pk=self.interv_a.pk)).status_code, 404)
        self.connecter(self.tech_a)
        self.assertEqual(self.client.get(self.url("rapport_pdf", pk=self.interv_a.pk)).status_code, 200)


# ---------------------------------------------------------------------
# 3. Lecture seule (abonnement expiré ou suspendu)
# ---------------------------------------------------------------------
class LectureSeuleTests(BaseApiTest):
    def assertLectureSeule(self):
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.get(self.url("client-list")).status_code, 200)
        self.assertEqual(self.client.get(self.url("mon_profil")).status_code, 200)
        ecriture = self.client.post(self.url("client-list"), {"nom": "Nouveau", "telephone": "92000000"},
                                    format="json")
        self.assertEqual(ecriture.status_code, 403)
        self.assertEqual(self.client.patch(self.url("client-detail", pk=self.client_a.pk),
                                           {"nom": "Modifié"}, format="json").status_code, 403)
        self.assertFalse(Client.objects.filter(nom__in=["Nouveau", "Modifié"]).exists())

    def test_compte_suspendu(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.SUSPENDU)
        self.assertLectureSeule()

    def test_compte_expire(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.EXPIRE)
        self.assertLectureSeule()

    def test_abonnement_actif_dont_la_date_est_depassee_passe_en_lecture_seule(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(
            date_fin_abonnement=timezone.localdate() - timedelta(days=1))
        self.assertLectureSeule()
        self.ent_a.refresh_from_db()
        self.assertEqual(self.ent_a.statut, Entreprise.Statut.EXPIRE)

    def test_essai_termine_passe_en_lecture_seule(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(
            statut=Entreprise.Statut.ESSAI, date_fin_essai=timezone.localdate() - timedelta(days=1))
        self.assertLectureSeule()

    def test_le_technicien_aussi_est_bloque_en_ecriture(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.SUSPENDU)
        self.connecter(self.tech_a)
        self.assertEqual(self.client.get(self.url("intervention-list")).status_code, 200)
        reponse = self.client.post(self.url("intervention-rapport", pk=self.interv_a.pk),
                                   {"diagnostic": "x"}, format="json")
        self.assertEqual(reponse.status_code, 403)

    def test_la_prolongation_retablit_l_ecriture(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.SUSPENDU)
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.ACTIF)
        self.connecter(self.gerant_a)
        reponse = self.client.post(self.url("client-list"), {"nom": "Rouvert", "telephone": "93000000"},
                                   format="json")
        self.assertEqual(reponse.status_code, 201, reponse.content)


# ---------------------------------------------------------------------
# 4. Suppression avec historique : plus d'erreur 500
# ---------------------------------------------------------------------
class SuppressionTests(BaseApiTest):
    def test_client_avec_historique_409_et_message_clair(self):
        self.connecter(self.gerant_a)
        reponse = self.client.delete(self.url("client-detail", pk=self.client_a.pk))
        self.assertEqual(reponse.status_code, 409)
        self.assertIn("historique", reponse.json()["detail"])
        self.assertTrue(Client.objects.filter(pk=self.client_a.pk).exists())

    def test_client_sans_historique_peut_etre_supprime(self):
        vierge = Client.objects.create(entreprise=self.ent_a, nom="Vierge", telephone="94000000")
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.delete(self.url("client-detail", pk=vierge.pk)).status_code, 204)

    def test_intervention_en_cours_ou_avec_rapport_409(self):
        self.connecter(self.gerant_a)
        reponse = self.client.delete(self.url("intervention-detail", pk=self.interv_a.pk))  # a un rapport
        self.assertEqual(reponse.status_code, 409)
        self.assertIn("annulez", reponse.json()["detail"])
        en_cours = self.nouvelle_intervention(self.ent_a, self.client_a, self.gerant_a, "INT-A-9",
                                              statut=S.EN_COURS)
        self.assertEqual(self.client.delete(self.url("intervention-detail", pk=en_cours.pk)).status_code, 409)

    def test_intervention_nouvelle_peut_etre_supprimee(self):
        simple = self.nouvelle_intervention(self.ent_a, self.client_a, self.gerant_a, "INT-A-8")
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.delete(self.url("intervention-detail", pk=simple.pk)).status_code, 204)

    def test_intervention_deja_facturee_409(self):
        simple = self.nouvelle_intervention(self.ent_a, self.client_a, self.gerant_a, "INT-A-7")
        Facture.objects.create(entreprise=self.ent_a, client=self.client_a, cree_par=self.gerant_a,
                               intervention=simple)
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.delete(self.url("intervention-detail", pk=simple.pk)).status_code, 409)

    def test_facture_avec_paiement_409(self):
        Paiement.objects.create(entreprise=self.ent_a, facture=self.facture_a, montant=1000,
                                mode=Paiement.Mode.ESPECES, enregistre_par=self.gerant_a)
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.delete(self.url("facture-detail", pk=self.facture_a.pk)).status_code, 409)

    def test_le_technicien_ne_peut_pas_supprimer(self):
        self.connecter(self.tech_a)
        self.assertEqual(self.client.delete(self.url("intervention-detail", pk=self.interv_a.pk)).status_code, 403)


# ---------------------------------------------------------------------
# 5. Synchronisation hors-ligne et dernière connexion
# ---------------------------------------------------------------------
class SynchronisationTests(BaseApiTest):
    def test_modifie_depuis_ne_renvoie_que_les_interventions_recentes(self):
        ancienne_date = timezone.now() - timedelta(days=3)
        Intervention.objects.filter(pk=self.interv_a.pk).update(updated_at=ancienne_date)
        borne = (timezone.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.connecter(self.gerant_a)
        reponse = self.client.get(self.url("intervention-list"), {"modifie_depuis": borne})
        self.assertEqual(reponse.status_code, 200)
        numeros = {i["numero"] for i in liste(reponse)}
        self.assertEqual(numeros, {"INT-A-2"})

    def test_modifie_depuis_disponible_sur_clients_devis_et_factures(self):
        futur = (timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.connecter(self.gerant_a)
        for nom in ("client-list", "devis-list", "facture-list", "intervention-list"):
            reponse = self.client.get(self.url(nom), {"modifie_depuis": futur})
            self.assertEqual(reponse.status_code, 200, nom)
            self.assertEqual(liste(reponse), [], nom)

    def test_modifie_depuis_invalide_400(self):
        self.connecter(self.gerant_a)
        reponse = self.client.get(self.url("intervention-list"), {"modifie_depuis": "hier"})
        self.assertEqual(reponse.status_code, 400)

    def test_modifie_depuis_respecte_l_isolation_et_le_technicien(self):
        passe = (timezone.now() - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.connecter(self.tech_a)
        numeros = {i["numero"] for i in liste(self.client.get(self.url("intervention-list"),
                                                              {"modifie_depuis": passe}))}
        self.assertEqual(numeros, {"INT-A-1"})


class DerniereConnexionTests(BaseApiTest):
    def test_le_login_jwt_met_a_jour_derniere_connexion(self):
        self.assertIsNone(self.gerant_a.derniere_connexion)
        reponse = self.client.post(self.url("login"),
                                   {"identifiant": "gerant_a", "password": MOT_DE_PASSE}, format="json")
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertIn("access", reponse.json())
        self.gerant_a.refresh_from_db()
        self.assertIsNotNone(self.gerant_a.derniere_connexion)
        self.assertLess(timezone.now() - self.gerant_a.derniere_connexion, timedelta(seconds=30))

    def test_un_login_refuse_ne_met_rien_a_jour(self):
        reponse = self.client.post(self.url("login"),
                                   {"identifiant": "gerant_a", "password": "mauvais"}, format="json")
        self.assertEqual(reponse.status_code, 401)
        self.gerant_a.refresh_from_db()
        self.assertIsNone(self.gerant_a.derniere_connexion)