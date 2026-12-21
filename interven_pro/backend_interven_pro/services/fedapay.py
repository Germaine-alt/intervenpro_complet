"""
IntervenPro — client FedaPay (API REST, via `requests` : aucune nouvelle dépendance).

Flux :
  1. creer_transaction()   -> crée la transaction + génère le lien de paiement (checkout FedaPay)
  2. le gérant paie sur la page FedaPay (Mobile Money : T-Money, Moov Money...)
  3. lire_transaction()    -> relit la transaction CHEZ FEDAPAY pour connaître son vrai statut
  4. verifier_signature()  -> contrôle la signature des webhooks (X-FEDAPAY-SIGNATURE)

Règle d'or : on ne fait jamais confiance à ce que le navigateur ou un webhook affirme ; le statut
est toujours relu auprès de FedaPay avec la clé secrète.
"""
import hashlib
import hmac
import logging
import re
import time

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

STATUTS_SUCCES = {"approved", "transferred"}
STATUTS_ECHEC = {"declined", "canceled", "cancelled", "refunded", "expired"}


class FedaPayError(Exception):
    """Erreur de communication avec FedaPay (message affichable à l'utilisateur)."""


def _base_url():
    return "https://api.fedapay.com/v1" if settings.FEDAPAY_ENV == "live" else "https://sandbox-api.fedapay.com/v1"


def _appel(methode, chemin, **kwargs):
    if not settings.FEDAPAY_SECRET_KEY:
        raise FedaPayError("Le paiement en ligne n'est pas encore configuré.")
    try:
        r = requests.request(
            methode, _base_url() + chemin, timeout=20,
            headers={"Authorization": f"Bearer {settings.FEDAPAY_SECRET_KEY}",
                     "Content-Type": "application/json"},
            **kwargs)
    except requests.RequestException as exc:
        logger.error("FedaPay injoignable : %s", exc)
        raise FedaPayError("Le service de paiement est injoignable. Réessayez dans un instant.") from exc
    if r.status_code >= 400:
        logger.error("FedaPay %s %s -> %s : %s", methode, chemin, r.status_code, r.text[:500])
        raise FedaPayError("Le service de paiement a refusé la demande.")
    try:
        return r.json()
    except ValueError as exc:
        raise FedaPayError("Réponse invalide du service de paiement.") from exc


def _objet(data):
    """FedaPay enveloppe souvent l'objet sous une clé 'v1/transaction' : on le déballe."""
    if isinstance(data, dict):
        for cle, valeur in data.items():
            if cle.startswith("v1/") and isinstance(valeur, dict):
                return valeur
    return data


def _telephone_togo(numero):
    """8 chiffres locaux (ex. 90123456) si le numéro est un numéro togolais valide, sinon None."""
    chiffres = re.sub(r"\D", "", numero or "")
    if chiffres.startswith("228") and len(chiffres) == 11:
        chiffres = chiffres[3:]
    return chiffres if len(chiffres) == 8 else None


def creer_transaction(*, montant, description, callback_url, prenom, nom, email, telephone=""):
    """Crée la transaction puis le lien de paiement. Retourne (id_transaction, url_paiement)."""
    client = {"firstname": prenom or nom, "lastname": nom or prenom, "email": email}
    if settings.FEDAPAY_ENV != "live":
        # Sandbox : les seuls numéros « paiement réussi » (64000001, 66000001) sont des numéros du Bénin.
        # Avec un client togolais, la page de paiement refuse ces numéros : on envoie donc un numéro de test.
        client["phone_number"] = {"number": "66000001", "country": "bj"}
    else:
        tel = _telephone_togo(telephone)
        if tel:
            client["phone_number"] = {"number": tel, "country": "tg"}

    tx = _objet(_appel("POST", "/transactions", json={
        "description": description,
        "amount": int(montant),
        "currency": {"iso": "XOF"},
        "callback_url": callback_url,
        "customer": client,
    }))
    tx_id = tx.get("id")
    if not tx_id:
        raise FedaPayError("Réponse inattendue du service de paiement.")

    jeton = _appel("POST", f"/transactions/{tx_id}/token")
    url = jeton.get("url") or _objet(jeton).get("url")
    if not url:
        raise FedaPayError("Lien de paiement indisponible.")
    return str(tx_id), url


def lire_transaction(tx_id):
    """Relit la transaction chez FedaPay (source de vérité) : dict avec 'status', 'amount'..."""
    return _objet(_appel("GET", f"/transactions/{tx_id}"))


def verifier_signature(corps, en_tete, tolerance_s=600):
    """Vérifie X-FEDAPAY-SIGNATURE (format `t=<timestamp>,s=<hmac sha256 de "t.corps">`).

    Sans FEDAPAY_WEBHOOK_SECRET, la vérification est sautée (le statut est de toute façon relu
    auprès de FedaPay) — à renseigner absolument en production.
    """
    secret = settings.FEDAPAY_WEBHOOK_SECRET
    if not secret:
        logger.warning("FEDAPAY_WEBHOOK_SECRET absent : signature du webhook non vérifiée.")
        return True
    if not en_tete:
        return False
    parties = dict(p.split("=", 1) for p in en_tete.split(",") if "=" in p)
    horodatage, recue = parties.get("t"), parties.get("s")
    if not horodatage or not recue:
        return False
    try:
        if abs(time.time() - int(horodatage)) > tolerance_s:  # anti-rejeu
            return False
    except ValueError:
        return False
    attendue = hmac.new(secret.encode(), f"{horodatage}.".encode() + corps, hashlib.sha256).hexdigest()
    return hmac.compare_digest(attendue, recue)
