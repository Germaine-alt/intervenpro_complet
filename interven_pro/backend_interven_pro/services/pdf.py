"""
IntervenPro — génération des PDF avec ReportLab : devis, factures, rapports d'intervention.

Chaque fonction pdf_xxx(objet) renvoie le PDF en octets (bytes) et n'écrit rien sur le disque.
enregistrer_pdf() range ensuite le résultat dans le champ `pdf` du modèle.

Polices : placez DejaVuSans.ttf et DejaVuSans-Bold.ttf dans services/fonts/ pour que les
caractères éwé (ɖ, ɛ, ɔ, ŋ, ƒ…) s'impriment correctement. Sans ces fichiers, Helvetica est
utilisée : les accents français passent, mais pas les lettres éwé.

Règle métier : le rapport d'intervention ne montre JAMAIS de prix (le technicien n'y a pas accès).
"""
import io
import logging
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from django.core.files.base import ContentFile
from django.utils import timezone
from django.utils.text import get_valid_filename
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image as RLImage, KeepTogether, PageTemplate, Paragraph, Spacer, Table,
    TableStyle,
)

logger = logging.getLogger(__name__)

# --- Mise en page ------------------------------------------------------
PRIMAIRE = colors.HexColor("#1F4E79")
TEXTE = colors.HexColor("#101828")
GRIS_FOND = colors.HexColor("#F2F4F7")
GRIS_LIGNE = colors.HexColor("#D0D5DD")
GRIS_TEXTE = colors.HexColor("#667085")
ROUGE = colors.HexColor("#B42318")
VERT = colors.HexColor("#067647")

LARGEUR_UTILE = 174 * mm  # A4 (210 mm) moins 2 marges de 18 mm
POLICES_DIR = Path(__file__).resolve().parent / "fonts"
_POLICES = None


def _polices():
    """(normale, gras) : DejaVu Sans si les fichiers sont présents, sinon Helvetica."""
    global _POLICES
    if _POLICES is None:
        normale = POLICES_DIR / "DejaVuSans.ttf"
        gras = POLICES_DIR / "DejaVuSans-Bold.ttf"
        if normale.exists() and gras.exists():
            pdfmetrics.registerFont(TTFont("DejaVu", str(normale)))
            pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(gras)))
            pdfmetrics.registerFontFamily(
                "DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
            _POLICES = ("DejaVu", "DejaVu-Bold")
        else:
            logger.warning("Polices DejaVu absentes de %s : repli sur Helvetica.", POLICES_DIR)
            _POLICES = ("Helvetica", "Helvetica-Bold")
    return _POLICES


def _styles():
    normale, gras = _polices()

    def style(nom, **kw):
        params = dict(fontName=normale, fontSize=9, leading=12.5, textColor=TEXTE)
        params.update(kw)
        return ParagraphStyle(nom, **params)

    return {
        "n": style("n"),
        "gras": style("gras", fontName=gras),
        "droite": style("droite", alignment=TA_RIGHT),
        "petit": style("petit", fontSize=8, leading=11, textColor=GRIS_TEXTE),
        "entreprise": style("entreprise", fontName=gras, fontSize=12, leading=15, textColor=PRIMAIRE),
        "titre": style("titre", fontName=gras, fontSize=20, leading=25, textColor=PRIMAIRE,
                       alignment=TA_RIGHT, spaceAfter=4),
        "etiquette": style("etiquette", fontName=gras, fontSize=7.5, leading=10, textColor=GRIS_TEXTE),
        "section": style("section", fontName=gras, fontSize=9, leading=12, textColor=PRIMAIRE,
                         spaceBefore=12, spaceAfter=4, keepWithNext=1),  # jamais de titre orphelin
        "th": style("th", fontName=gras, fontSize=8.5, textColor=colors.white),
        "th_d": style("th_d", fontName=gras, fontSize=8.5, textColor=colors.white, alignment=TA_RIGHT),
        "td_d": style("td_d", alignment=TA_RIGHT),
        "fort_g": style("fort_g", fontName=gras, fontSize=10.5, leading=14, textColor=colors.white),
        "fort_d": style("fort_d", fontName=gras, fontSize=10.5, leading=14, textColor=colors.white,
                        alignment=TA_RIGHT),
        "alerte": style("alerte", fontName=gras, textColor=ROUGE),
    }


# --- Utilitaires de texte ----------------------------------------------
def _p(texte, style):
    """Paragraphe sûr : le texte saisi par un utilisateur (&, <, >) est échappé."""
    return Paragraph(escape(str(texte if texte is not None else "")).replace("\n", "<br/>"), style)


def _montant(valeur, devise="XOF"):
    symbole = "F CFA" if devise in ("XOF", "XAF") else devise
    return f"{int(valeur or 0):,}".replace(",", "\u00a0") + "\u00a0" + symbole


def _nombre(valeur):
    """Décimal sans zéros inutiles, virgule française : 2.00 -> 2 ; 1.50 -> 1,5."""
    texte = format(Decimal(valeur or 0).normalize(), "f")
    return texte.replace(".", ",")


def _date(d):
    return d.strftime("%d/%m/%Y") if d else ""


def _date_heure(dt):
    if not dt:
        return ""
    if timezone.is_aware(dt):
        dt = timezone.localtime(dt)
    return dt.strftime("%d/%m/%Y à %H:%M")


def _duree(debut, fin):
    if not (debut and fin) or fin < debut:
        return ""
    minutes = int((fin - debut).total_seconds() // 60)
    heures, reste = divmod(minutes, 60)
    return f"{heures} h {reste:02d} min" if heures else f"{reste} min"


def _adresse_texte(adresse):
    if not adresse:
        return ""
    morceaux = [" ".join((adresse.adresse or "").split()), adresse.quartier, adresse.ville]
    return ", ".join(m for m in morceaux if m)


def _adresse_principale(client):
    adresses = list(client.adresses.all())
    principale = next((a for a in adresses if a.principale), adresses[0] if adresses else None)
    return _adresse_texte(principale)


def nom_fichier(prefixe, numero):
    """Nom de fichier sûr : devis-DEV-2026-0001.pdf"""
    return get_valid_filename(f"{prefixe}-{numero or 'brouillon'}") + ".pdf"


# --- Images ------------------------------------------------------------
def _image(fichier, largeur_max, hauteur_max, max_px=1000):
    """Image d'un ImageField, réduite (PDF légers) et redressée (orientation EXIF des photos de
    téléphone). Renvoie None si le fichier est absent ou illisible : le PDF se génère quand même."""
    if not fichier:
        return None
    try:
        fichier.open("rb")
        try:
            donnees = fichier.read()
        finally:
            fichier.close()
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(donnees)))
        if img.mode in ("RGBA", "LA", "P"):  # transparence (signature PNG) : fond blanc
            img = img.convert("RGBA")
            fond = Image.new("RGB", img.size, "white")
            fond.paste(img, mask=img.split()[-1])
            img = fond
        else:
            img = img.convert("RGB")
        img.thumbnail((max_px, max_px))
        tampon = io.BytesIO()
        img.save(tampon, "JPEG", quality=80)
        tampon.seek(0)
        largeur, hauteur = img.size
        ratio = min(largeur_max / largeur, hauteur_max / hauteur)
        flowable = RLImage(tampon, width=largeur * ratio, height=hauteur * ratio)
        flowable.hAlign = "LEFT"
        return flowable
    except Exception:  # noqa: BLE001 — une image illisible ne doit pas empêcher le PDF
        logger.warning("Image illisible ignorée dans le PDF : %s", getattr(fichier, "name", "?"), exc_info=True)
        return None


# --- Éléments communs --------------------------------------------------
def _decorer(pied, filigrane=None):
    """Pied de page (texte + numéro de page) et filigrane éventuel (texte, couleur)."""
    normale, gras = _polices()

    def dessiner(canvas, doc):
        if filigrane:
            texte, couleur = filigrane
            canvas.saveState()
            canvas.setFillColor(colors.Color(couleur.red, couleur.green, couleur.blue, alpha=0.10))
            canvas.setFont(gras, 80)
            canvas.translate(A4[0] / 2, A4[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, texte)
            canvas.restoreState()
        canvas.saveState()
        canvas.setStrokeColor(GRIS_LIGNE)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
        canvas.setFont(normale, 7.5)
        canvas.setFillColor(GRIS_TEXTE)
        canvas.drawString(18 * mm, 10.5 * mm, pied)
        canvas.drawRightString(A4[0] - 18 * mm, 10.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return dessiner


def _construire(story, titre, auteur, pied, filigrane=None):
    tampon = io.BytesIO()
    doc = BaseDocTemplate(
        tampon, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=22 * mm, title=titre, author=auteur)
    # Cadre sans marge interne : les tableaux de 174 mm s'alignent exactement sur les marges.
    cadre = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="principal")
    doc.addPageTemplates([PageTemplate(id="page", frames=[cadre], onPage=_decorer(pied, filigrane))])
    doc.build(story)
    return tampon.getvalue()


def _entete(entreprise, titre, infos, S):
    """Coordonnées de l'entreprise (avec logo) à gauche, titre et références du document à droite."""
    gauche = []
    logo = _image(entreprise.logo, 45 * mm, 20 * mm, max_px=500)
    if logo:
        gauche += [logo, Spacer(1, 3)]
    gauche.append(_p(entreprise.nom, S["entreprise"]))
    for ligne in (entreprise.adresse, entreprise.ville):
        if ligne:
            gauche.append(_p(ligne, S["n"]))
    if entreprise.telephone:
        gauche.append(_p(f"Tél : {entreprise.telephone}", S["n"]))
    if entreprise.email:
        gauche.append(_p(entreprise.email, S["n"]))
    if entreprise.numero_fiscal:
        gauche.append(_p(f"N° fiscal : {entreprise.numero_fiscal}", S["n"]))

    droite = [_p(titre, S["titre"])]
    for etiquette, valeur in infos:
        if valeur:
            droite.append(Paragraph(f"{escape(etiquette)} <b>{escape(str(valeur))}</b>", S["droite"]))

    t = Table([[gauche, droite]], colWidths=[LARGEUR_UTILE * 0.55, LARGEUR_UTILE * 0.45])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def _bloc_client(etiquette, client, adresse, S):
    contenu = [_p(etiquette.upper(), S["etiquette"]), _p(client.nom, S["gras"])]
    if adresse:
        contenu.append(_p(adresse, S["n"]))
    if client.telephone:
        contenu.append(_p(f"Tél : {client.telephone}", S["n"]))
    if client.email:
        contenu.append(_p(client.email, S["n"]))
    t = Table([[contenu]], colWidths=[LARGEUR_UTILE * 0.55], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GRIS_FOND),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def _table_lignes(lignes, devise, S):
    lignes = list(lignes)
    avec_remise = any(Decimal(l.remise_pct or 0) != 0 for l in lignes)
    entetes = ["Désignation", "Qté", "Prix unitaire"] + (["Remise"] if avec_remise else []) + ["Total"]
    largeurs = [66, 16, 36, 18, 38] if avec_remise else [84, 18, 36, 36]
    donnees = [[_p(h, S["th"] if i == 0 else S["th_d"]) for i, h in enumerate(entetes)]]
    for l in lignes:
        ligne = [_p(l.designation, S["n"]), _p(_nombre(l.quantite), S["td_d"]),
                 _p(_montant(l.prix_unitaire, devise), S["td_d"])]
        if avec_remise:
            remise = Decimal(l.remise_pct or 0)
            ligne.append(_p(f"{_nombre(remise)} %" if remise else "", S["td_d"]))
        ligne.append(_p(_montant(l.total_ligne, devise), S["td_d"]))
        donnees.append(ligne)
    t = Table(donnees, colWidths=[w * mm for w in largeurs], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMAIRE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, GRIS_LIGNE),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _table_totaux(rangees, S):
    """rangees : liste de (libellé, valeur, mis_en_avant). La ligne mise en avant est sur fond bleu."""
    donnees, fonds = [], []
    for i, (libelle, valeur, fort) in enumerate(rangees):
        donnees.append([_p(libelle, S["fort_g"] if fort else S["n"]),
                        _p(valeur, S["fort_d"] if fort else S["td_d"])])
        if fort:
            fonds.append(("BACKGROUND", (0, i), (-1, i), PRIMAIRE))
    t = Table(donnees, colWidths=[52 * mm, 48 * mm], hAlign="RIGHT")
    t.setStyle(TableStyle([
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ] + fonds))
    return t


def _section(titre, texte, S, style="n"):
    return [_p(titre, S["section"]), _p(texte, S[style])]


def _paires(paires, S, largeurs=(27 * mm, 58 * mm)):
    """Petit tableau étiquette / valeur ; les valeurs vides sont ignorées."""
    donnees = [[_p(e, S["petit"]), _p(v, S["n"])] for e, v in paires if v]
    if not donnees:
        return ""
    t = Table(donnees, colWidths=list(largeurs))
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    return t


def _zone_signature(libelle, S, image=None, largeur=80 * mm, hauteur=28 * mm):
    contenu = [_p(libelle, S["petit"])]
    contenu.append(image if image else Spacer(1, hauteur - 14))
    t = Table([[contenu]], colWidths=[largeur], rowHeights=[hauteur], hAlign="RIGHT")
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, GRIS_LIGNE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


# --- Devis -------------------------------------------------------------
def pdf_devis(devis):
    """PDF d'un devis. `devis` doit idéalement être chargé avec entreprise, client et lignes."""
    S = _styles()
    ent, client = devis.entreprise, devis.client
    infos = [("N°", devis.numero), ("Émis le", _date(devis.date_emission)),
             ("Valable jusqu'au", _date(devis.date_validite))]
    if devis.intervention:
        infos.append(("Intervention", devis.intervention.numero))

    story = [
        _entete(ent, "DEVIS", infos, S), Spacer(1, 10 * mm),
        _bloc_client("Client", client, _adresse_principale(client), S), Spacer(1, 7 * mm),
        _table_lignes(devis.lignes.all(), ent.devise, S), Spacer(1, 4 * mm),
        KeepTogether(_table_totaux([("Total", _montant(devis.montant_total, ent.devise), True)], S)),
    ]
    # Conditions et zone de signature restent ensemble (jamais de signature seule sur une page).
    conditions = devis.conditions or ent.conditions_prestation
    fin = _section("CONDITIONS", conditions, S, "petit") if conditions else []
    fin += [Spacer(1, 8 * mm), _zone_signature("Bon pour accord (date et signature du client)", S)]
    story.append(KeepTogether(fin))

    filigrane = ("BROUILLON", ROUGE) if devis.statut == "brouillon" else None
    return _construire(story, f"Devis {devis.numero}", ent.nom, f"{ent.nom} — Devis {devis.numero}", filigrane)


# --- Facture -----------------------------------------------------------
def pdf_facture(facture):
    """PDF d'une facture avec ses paiements. Un brouillon porte le filigrane BROUILLON."""
    S = _styles()
    ent, client, devise = facture.entreprise, facture.client, facture.entreprise.devise
    numero = facture.numero or "Brouillon"
    infos = [("N°", numero), ("Émise le", _date(facture.date_emission)),
             ("Échéance", _date(facture.date_echeance))]
    if facture.devis:
        infos.append(("Devis", facture.devis.numero))
    if facture.intervention:
        infos.append(("Intervention", facture.intervention.numero))

    story = [
        _entete(ent, "FACTURE", infos, S), Spacer(1, 10 * mm),
        _bloc_client("Facturé à", client, _adresse_principale(client), S), Spacer(1, 7 * mm),
        _table_lignes(facture.lignes.all(), devise, S), Spacer(1, 4 * mm),
        KeepTogether(_table_totaux([
            ("Total", _montant(facture.montant_total, devise), False),
            ("Déjà payé", _montant(facture.montant_paye, devise), False),
            ("Reste à payer", _montant(facture.solde, devise), True),
        ], S)),
    ]

    paiements = list(facture.paiements.all())
    if paiements:
        donnees = [[_p(h, S["th"] if i < 3 else S["th_d"]) for i, h in
                    enumerate(["Date", "Mode", "Référence", "Montant"])]]
        for p in paiements:
            donnees.append([_p(_date(p.date_paiement), S["n"]), _p(p.get_mode_display(), S["n"]),
                            _p(p.reference, S["n"]), _p(_montant(p.montant, devise), S["td_d"])])
        t = Table(donnees, colWidths=[28 * mm, 40 * mm, 56 * mm, 50 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMAIRE),
            ("LINEBELOW", (0, 1), (-1, -1), 0.5, GRIS_LIGNE),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story += [_p("PAIEMENTS REÇUS", S["section"]), t]

    if facture.statut == "annulee":
        motif = f" Motif : {facture.motif_annulation}" if facture.motif_annulation else ""
        story += [Spacer(1, 4 * mm),
                  _p(f"Facture annulée le {_date(facture.annulee_le)}.{motif}", S["alerte"])]
    if ent.mentions_facture:
        story += _section("MENTIONS", ent.mentions_facture, S, "petit")

    filigrane = {"brouillon": ("BROUILLON", ROUGE), "annulee": ("ANNULÉE", ROUGE),
                 "payee": ("PAYÉE", VERT)}.get(facture.statut)
    return _construire(story, f"Facture {numero}", ent.nom, f"{ent.nom} — Facture {numero}", filigrane)


# --- Reçu de paiement ---------------------------------------------------
def pdf_recu(paiement):
    """Reçu remis au client pour un paiement enregistré sur une facture."""
    S = _styles()
    facture = paiement.facture
    ent, client, devise = paiement.entreprise, facture.client, paiement.entreprise.devise
    numero = f"REC-{paiement.pk:06d}"
    infos = [("N°", numero), ("Date", _date(paiement.date_paiement)), ("Facture", facture.numero)]
    story = [
        _entete(ent, "REÇU DE PAIEMENT", infos, S), Spacer(1, 10 * mm),
        _bloc_client("Reçu de", client, _adresse_principale(client), S), Spacer(1, 7 * mm),
        _paires([("Mode de paiement", paiement.get_mode_display()),
                 ("Référence", paiement.reference),
                 ("Facture", facture.numero)], S, largeurs=(38 * mm, 100 * mm)),
        Spacer(1, 6 * mm),
        KeepTogether(_table_totaux([
            ("Montant reçu", _montant(paiement.montant, devise), True),
            ("Total facture", _montant(facture.montant_total, devise), False),
            ("Déjà payé", _montant(facture.montant_paye, devise), False),
            ("Reste à payer", _montant(facture.solde, devise), False),
        ], S)),
    ]
    return _construire(story, f"Reçu {numero}", ent.nom, f"{ent.nom} — Reçu {numero}")


# --- Rapport d'intervention -------------------------------------------
def pdf_rapport(rapport):
    """PDF d'un rapport d'intervention : diagnostic, travaux, pièces (sans prix), photos, signature.
    Un rapport non soumis porte le filigrane BROUILLON."""
    S = _styles()
    interv = rapport.intervention
    ent, client = rapport.entreprise, interv.client
    infos = [("Intervention", interv.numero), ("Rédigé le", _date_heure(rapport.redige_le)),
             ("Soumis le", _date_heure(rapport.soumis_le))]

    equipement = interv.equipement
    texte_equipement = " ".join(filter(None, [equipement.type, equipement.marque, equipement.modele])) \
        if equipement else ""
    adresse = _adresse_texte(interv.adresse) or _adresse_principale(client)
    gauche = _paires([
        ("Client", client.nom), ("Téléphone", client.telephone), ("Adresse", adresse),
        ("Équipement", texte_equipement),
        ("N° de série", equipement.numero_serie if equipement else ""),
        ("Emplacement", equipement.emplacement if equipement else ""),
    ], S)
    droite = _paires([
        ("Service", interv.service.nom if interv.service else ""),
        ("Technicien", str(rapport.technicien)),
        ("Arrivée", _date_heure(interv.arrivee_le)), ("Début", _date_heure(interv.debut_le)),
        ("Fin", _date_heure(interv.fin_le)), ("Durée", _duree(interv.debut_le, interv.fin_le)),
    ], S)
    bloc_infos = Table([[gauche, droite]], colWidths=[LARGEUR_UTILE / 2] * 2)
    bloc_infos.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), GRIS_FOND),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    story = [_entete(ent, "RAPPORT D'INTERVENTION", infos, S), Spacer(1, 8 * mm), bloc_infos]
    for titre, texte in (("PROBLÈME SIGNALÉ", interv.description_probleme),
                         ("DIAGNOSTIC", rapport.diagnostic),
                         ("TRAVAUX RÉALISÉS", rapport.travaux_realises),
                         ("OBSERVATIONS", rapport.observations)):
        if texte:
            story += _section(titre, texte, S)

    pieces = list(rapport.pieces.all())
    if pieces:
        donnees = [[_p("Désignation", S["th"]), _p("Quantité", S["th_d"])]]
        donnees += [[_p(p.designation, S["n"]), _p(_nombre(p.quantite), S["td_d"])] for p in pieces]
        t = Table(donnees, colWidths=[134 * mm, 40 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMAIRE),
            ("LINEBELOW", (0, 1), (-1, -1), 0.5, GRIS_LIGNE),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story += [_p("PIÈCES UTILISÉES", S["section"]), t]

    ordre = {"avant": 0, "apres": 1, "autre": 2}
    photos = sorted(rapport.photos.all(), key=lambda p: (ordre.get(p.type, 3), p.id))
    if photos:
        cellules = []
        for photo in photos:
            legende = f"<b>{escape(photo.get_type_display())}</b>"
            if photo.legende:
                legende += f" — {escape(photo.legende)}"
            image = _image(photo.fichier, 82 * mm, 62 * mm)
            cellules.append([image, Paragraph(legende, S["petit"])] if image
                            else [Paragraph(legende + " (image indisponible)", S["petit"])])
        if len(cellules) % 2:
            cellules.append("")
        lignes_photos = [cellules[i:i + 2] for i in range(0, len(cellules), 2)]
        t = Table(lignes_photos, colWidths=[LARGEUR_UTILE / 2] * 2)
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story += [_p("PHOTOS", S["section"]), t]

    signature = _image(rapport.signature, 70 * mm, 20 * mm, max_px=600)
    technicien = Table([[[_p("Technicien", S["petit"]), _p(str(rapport.technicien), S["gras"])]]],
                       colWidths=[80 * mm], hAlign="LEFT")
    cellule_client = [_zone_signature("Signature du client", S, image=signature)]
    if rapport.nom_signataire:
        cellule_client += [Spacer(1, 2 * mm), _p(f"Signataire : {rapport.nom_signataire}", S["petit"])]
    pied_signatures = Table([[technicien, cellule_client]], colWidths=[LARGEUR_UTILE / 2] * 2)
    pied_signatures.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                         ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                         ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [Spacer(1, 8 * mm), KeepTogether(pied_signatures)]

    filigrane = None if rapport.soumis_le else ("BROUILLON", ROUGE)
    return _construire(story, f"Rapport {interv.numero}", ent.nom,
                       f"{ent.nom} — Rapport d'intervention {interv.numero}", filigrane)


# --- Enregistrement dans le champ `pdf` --------------------------------
def enregistrer_pdf(objet, contenu, nom):
    """Range le PDF dans le champ `pdf` du modèle en remplaçant l'ancienne version (pas de fichiers
    orphelins). Seul `pdf` est mis à jour : `updated_at` ne bouge pas, ce qui évite de polluer la
    synchronisation mobile."""
    if objet.pdf:
        objet.pdf.delete(save=False)
    objet.pdf.save(nom, ContentFile(contenu), save=False)
    objet.save(update_fields=["pdf"])