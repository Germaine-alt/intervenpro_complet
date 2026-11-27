"""
IntervenPro — tests du profil et des mots de passe.

Lancer : python manage.py test backend_interven_pro.tests_mot_de_passe
"""
import re
from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.utils import timezone

from backend_interven_pro.models import CodeReinitialisation, Entreprise, Utilisateur
from backend_interven_pro.tests import MOT_DE_PASSE, BaseApiTest

NOUVEAU = "Nouveau-Secret-2027!"


class BaseMotDePasse(BaseApiTest):
    def setUp(self):
        cache.clear()  # les limites de fréquence (5/heure…) sont stockées dans le cache

    def connexion_jwt(self, identifiant, mot_de_passe):
        return self.client.post(self.url("login"), {"identifiant": identifiant, "password": mot_de_passe},
                                format="json")

    def donner_un_email(self, utilisateur, email="gerant@test.tg"):
        Utilisateur.objects.filter(pk=utilisateur.pk).update(email=email)

    def demander_code(self, identifiant="gerant_a"):
        self.client.force_authenticate(None)
        return self.client.post(self.url("mot_de_passe_oublie"), {"identifiant": identifiant}, format="json")

    def dernier_code(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def reinitialiser(self, code, identifiant="gerant_a", mot_de_passe=NOUVEAU):
        return self.client.post(self.url("mot_de_passe_reinitialiser"), {
            "identifiant": identifiant, "code": code, "nouveau_password": mot_de_passe}, format="json")


class ProfilTests(BaseMotDePasse):
    def test_get_renvoie_aussi_telephone_et_email(self):
        self.connecter(self.gerant_a)
        donnees = self.client.get(self.url("mon_profil")).json()
        self.assertIn("telephone", donnees)
        self.assertIn("email", donnees)

    def test_modifier_son_profil(self):
        self.connecter(self.secretaire_a)
        r = self.client.patch(self.url("mon_profil"), {
            "nom": "Nouveau Nom", "telephone": "90111222", "email": "sec@test.tg"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.secretaire_a.refresh_from_db()
        self.assertEqual((self.secretaire_a.nom, self.secretaire_a.telephone, self.secretaire_a.email),
                         ("Nouveau Nom", "90111222", "sec@test.tg"))

    def test_role_et_identifiant_ne_changent_pas(self):
        self.connecter(self.tech_a)
        r = self.client.patch(self.url("mon_profil"), {"role": "gerant", "identifiant": "pirate"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.tech_a.refresh_from_db()
        self.assertEqual(self.tech_a.role, Utilisateur.Role.TECHNICIEN)
        self.assertEqual(self.tech_a.identifiant, "tech_a")

    def test_email_invalide_refuse(self):
        self.connecter(self.gerant_a)
        r = self.client.patch(self.url("mon_profil"), {"email": "pas-un-email"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_profil_modifiable_meme_en_lecture_seule(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.SUSPENDU)
        self.connecter(self.gerant_a)
        r = self.client.patch(self.url("mon_profil"), {"prenom": "Kofi"}, format="json")
        self.assertEqual(r.status_code, 200)


class ChangerMotDePasseTests(BaseMotDePasse):
    def changer(self, ancien=MOT_DE_PASSE, nouveau=NOUVEAU):
        return self.client.post(self.url("mot_de_passe_changer"),
                                {"ancien_password": ancien, "nouveau_password": nouveau}, format="json")

    def test_changement_reussi_puis_connexion_avec_le_nouveau(self):
        self.connecter(self.gerant_a)
        r = self.changer()
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.json()["tokens"])
        self.client.force_authenticate(None)
        self.assertEqual(self.connexion_jwt("gerant_a", NOUVEAU).status_code, 200)
        self.assertEqual(self.connexion_jwt("gerant_a", MOT_DE_PASSE).status_code, 401)

    def test_ancien_mot_de_passe_incorrect(self):
        self.connecter(self.gerant_a)
        r = self.changer(ancien="faux-mot-de-passe")
        self.assertEqual(r.status_code, 400)
        self.assertIn("ancien_password", r.json())

    def test_mot_de_passe_trop_faible_refuse(self):
        self.connecter(self.gerant_a)
        for faible in ("12345678", "court"):
            self.assertEqual(self.changer(nouveau=faible).status_code, 400)

    def test_nouveau_identique_a_l_ancien_refuse(self):
        self.connecter(self.gerant_a)
        self.assertEqual(self.changer(nouveau=MOT_DE_PASSE).status_code, 400)

    def test_les_anciens_refresh_tokens_sont_revoques(self):
        ancien_refresh = self.connexion_jwt("gerant_a", MOT_DE_PASSE).json()["refresh"]
        self.connecter(self.gerant_a)
        self.assertEqual(self.changer().status_code, 200)
        self.client.force_authenticate(None)
        r = self.client.post(self.url("refresh"), {"refresh": ancien_refresh}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_changement_possible_en_lecture_seule(self):
        Entreprise.objects.filter(pk=self.ent_a.pk).update(statut=Entreprise.Statut.EXPIRE)
        self.connecter(self.gerant_a)
        self.assertEqual(self.changer().status_code, 200)

    def test_sans_connexion_401(self):
        self.assertEqual(self.changer().status_code, 401)


class MotDePasseOublieTests(BaseMotDePasse):
    def test_parcours_complet(self):
        self.donner_un_email(self.gerant_a)
        self.assertEqual(self.demander_code().status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["gerant@test.tg"])
        r = self.reinitialiser(self.dernier_code())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.connexion_jwt("gerant_a", NOUVEAU).status_code, 200)
        self.assertEqual(self.connexion_jwt("gerant_a", MOT_DE_PASSE).status_code, 401)

    def test_la_reponse_est_identique_que_le_compte_existe_ou_non(self):
        self.donner_un_email(self.gerant_a)
        existant = self.demander_code("gerant_a")
        inconnu = self.demander_code("personne")
        self.assertEqual(existant.status_code, inconnu.status_code)
        self.assertEqual(existant.json(), inconnu.json())

    def test_compte_sans_email_aucun_envoi(self):
        self.assertEqual(self.demander_code("tech_a").status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_identifiant_email_sert_d_adresse(self):
        Utilisateur.objects.filter(pk=self.gerant_a.pk).update(identifiant="gerant@exemple.tg")
        self.assertEqual(self.demander_code("gerant@exemple.tg").status_code, 200)
        self.assertEqual(mail.outbox[0].to, ["gerant@exemple.tg"])

    def test_le_super_admin_n_est_pas_concerne(self):
        self.donner_un_email(self.super_admin, "root@test.tg")
        self.assertEqual(self.demander_code("root").status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_un_seul_envoi_par_minute(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        self.demander_code()
        self.assertEqual(len(mail.outbox), 1)

    def test_mauvais_code_refuse(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        r = self.reinitialiser("000000" if self.dernier_code() != "000000" else "111111")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.connexion_jwt("gerant_a", MOT_DE_PASSE).status_code, 200)

    def test_cinq_mauvais_essais_bloquent_meme_le_bon_code(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        bon = self.dernier_code()
        faux = "000000" if bon != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.reinitialiser(faux).status_code, 400)
        self.assertEqual(self.reinitialiser(bon).status_code, 400)

    def test_code_expire_refuse(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        CodeReinitialisation.objects.update(expire_le=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.reinitialiser(self.dernier_code()).status_code, 400)

    def test_code_a_usage_unique(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        code = self.dernier_code()
        self.assertEqual(self.reinitialiser(code).status_code, 200)
        self.assertEqual(self.reinitialiser(code, mot_de_passe="Autre-Secret-2028!").status_code, 400)

    def test_mot_de_passe_faible_ne_consomme_pas_le_code(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        code = self.dernier_code()
        self.assertEqual(self.reinitialiser(code, mot_de_passe="12345678").status_code, 400)
        self.assertEqual(self.reinitialiser(code).status_code, 200)

    def test_le_code_n_est_pas_stocke_en_clair(self):
        self.donner_un_email(self.gerant_a)
        self.demander_code()
        self.assertNotEqual(CodeReinitialisation.objects.get().code_hash, self.dernier_code())

    def test_les_sessions_existantes_sont_revoquees(self):
        self.donner_un_email(self.gerant_a)
        ancien_refresh = self.connexion_jwt("gerant_a", MOT_DE_PASSE).json()["refresh"]
        self.demander_code()
        self.assertEqual(self.reinitialiser(self.dernier_code()).status_code, 200)
        r = self.client.post(self.url("refresh"), {"refresh": ancien_refresh}, format="json")
        self.assertEqual(r.status_code, 401)


class GerantDepanneUnCollegueTests(BaseMotDePasse):
    def url_reset(self, utilisateur):
        return self.url("utilisateur_reinitialiser_mot_de_passe", pk=utilisateur.pk)

    def test_le_gerant_obtient_un_mot_de_passe_temporaire_qui_fonctionne(self):
        self.connecter(self.gerant_a)
        r = self.client.post(self.url_reset(self.tech_a))
        self.assertEqual(r.status_code, 200)
        temporaire = r.json()["mot_de_passe_temporaire"]
        self.client.force_authenticate(None)
        self.assertEqual(self.connexion_jwt("tech_a", temporaire).status_code, 200)
        self.assertEqual(self.connexion_jwt("tech_a", MOT_DE_PASSE).status_code, 401)

    def test_la_secretaire_et_le_technicien_sont_refuses(self):
        for utilisateur in (self.secretaire_a, self.tech_a):
            self.connecter(utilisateur)
            self.assertEqual(self.client.post(self.url_reset(self.tech_a2)).status_code, 403)

    def test_impossible_pour_un_utilisateur_d_une_autre_entreprise(self):
        self.connecter(self.gerant_b)
        self.assertEqual(self.client.post(self.url_reset(self.tech_a)).status_code, 404)

    def test_le_gerant_ne_peut_pas_reinitialiser_un_gerant(self):
        self.connecter(self.gerant_a)
        self.assertEqual(self.client.post(self.url_reset(self.gerant_a)).status_code, 404)