from rest_framework.views import exception_handler


def gestionnaire_erreurs(exc, context):
    """Ajoute une clé « detail » lisible aux erreurs de validation (400), pour que le front
    puisse afficher le message tel quel (sinon : liste ou non_field_errors illisibles)."""
    reponse = exception_handler(exc, context)
    if reponse is None or reponse.status_code != 400:
        return reponse
    donnees = reponse.data
    message = None
    if isinstance(donnees, list) and donnees:
        message = str(donnees[0])
        reponse.data = {"detail": message, "non_field_errors": donnees}
    elif isinstance(donnees, dict) and "detail" not in donnees:
        erreurs = donnees.get("non_field_errors")
        if erreurs:
            message = str(erreurs[0])
        else:
            for champ, valeur in donnees.items():
                premier = valeur[0] if isinstance(valeur, (list, tuple)) and valeur else valeur
                if isinstance(premier, str):
                    message = f"{champ} : {premier}"
                    break
        if message:
            donnees["detail"] = message
    return reponse
