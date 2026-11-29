"""Envoi des notifications push (Firebase Cloud Messaging)."""
import json
import logging
import os
import threading

from django.db import connections, transaction

logger = logging.getLogger(__name__)

_app = None
_deja_tente = False


def _firebase_app():
    """Initialise Firebase une seule fois. Renvoie None si les identifiants sont absents :
    le push est alors simplement désactivé, le reste de l'API fonctionne normalement."""
    global _app, _deja_tente
    if _app is not None or _deja_tente:
        return _app
    _deja_tente = True

    chemin = os.environ.get("FIREBASE_CREDENTIALS")        # chemin du fichier JSON
    contenu = os.environ.get("FIREBASE_CREDENTIALS_JSON")  # ou le JSON lui-même (production)
    if not chemin and not contenu:
        logger.warning("Push désactivé : FIREBASE_CREDENTIALS n'est pas défini.")
        return None
    try:
        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate(json.loads(contenu) if contenu else chemin)
        _app = firebase_admin.initialize_app(cred)
    except Exception:
        logger.exception("Impossible d'initialiser Firebase.")
    return _app


def _envoyer(utilisateur_id, titre, message, type_objet, objet_id):
    try:
        app = _firebase_app()
        if app is None:
            return
        from firebase_admin import messaging

        from backend_interven_pro.models import AppareilPush

        tokens = list(AppareilPush.objects.filter(utilisateur_id=utilisateur_id)
                      .values_list("token", flat=True))
        if not tokens:
            return

        msg = messaging.MulticastMessage(
            tokens=tokens,
            notification=messaging.Notification(title=titre, body=message[:200]),
            # Toutes les valeurs de `data` doivent être des chaînes.
            data={"type_objet": type_objet or "", "objet_id": str(objet_id or "")},
            android=messaging.AndroidConfig(priority="high"),
        )
        reponse = messaging.send_each_for_multicast(msg, app=app)

        # Un token périmé (app désinstallée…) est supprimé pour ne plus être utilisé.
        invalides = [
            token for token, r in zip(tokens, reponse.responses)
            if not r.success and isinstance(
                r.exception, (messaging.UnregisteredError, messaging.SenderIdMismatchError))
        ]
        if invalides:
            AppareilPush.objects.filter(token__in=invalides).delete()
    except Exception:
        logger.exception("Échec de l'envoi du push à l'utilisateur %s.", utilisateur_id)
    finally:
        connections.close_all()  # le thread a ouvert sa propre connexion à la base


def notifier_par_push(utilisateur_id, titre, message="", type_objet="", objet_id=None):
    """À appeler juste après la création d'une Notification.
    L'envoi part une fois la transaction validée, dans un thread : il ne ralentit pas la
    requête et ne peut jamais la faire échouer."""
    def lancer():
        threading.Thread(
            target=_envoyer, args=(utilisateur_id, titre, message, type_objet, objet_id), daemon=True
        ).start()

    try:
        transaction.on_commit(lancer)
    except Exception:
        logger.exception("Push non planifié.")