import { Component, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

interface Module {
  id: string;
  icone: string;
  titre: string;
  resume: string;
  points: string[];
}

@Component({
  imports: [RouterLink],
  selector: 'app-fonctionnalites',
  styleUrl: './fonctionnalites.css',
  templateUrl: './fonctionnalites.html',
})
export class Fonctionnalites {
  /** Onglet actif du parcours d'une prestation */
  readonly onglet = signal(0);

  choisir(index: number, event: Event): void {
    event.preventDefault();
    this.onglet.set(index);
  }

  readonly onglets = [
    { titre: 'Du client à l\'intervention', image: '/temp2/images/click_1.jpg', texte: 'Le client appelle, la secrétaire crée ou retrouve sa fiche, enregistre la demande, planifie l\'intervention et affecte un technicien.' },
    { titre: 'Sur le terrain', image: '/temp2/images/click_2.jpg', texte: 'Le technicien voit sa mission, signale « Je pars », « Je suis arrivé », « Commencer » puis « Terminer », et soumet son rapport avec photos.' },
    { titre: 'Facturation et encaissement', image: '/temp2/images/click_3.jpg', texte: 'Après validation, la facture est créée (ou le devis accepté transformé), envoyée par lien ou WhatsApp, puis le paiement est enregistré et le solde mis à jour.' },
    { titre: 'Pilotage de l\'activité', image: '/temp2/images/click_4.jpg', texte: 'L\'intervention reste dans l\'historique du client et de l\'équipement, et le tableau de bord suit retards, chiffre d\'affaires et impayés.' },
  ];



  /** Les 3 grands ensembles du MVP (sections 2 et 5 du cahier des charges) */
    /** Problèmes résolus (section 2.1) et objectifs du MVP (section 3) */
  readonly problemes = [
    {
      icone: 'fa-clipboard-list',
      titre: 'Demandes perdues',
      probleme: 'Les demandes arrivent par appel ou WhatsApp, sont notées sur un cahier, puis oubliées.',
      solution: 'Toutes les demandes clients sont enregistrées au même endroit.',
    },
    {
      icone: 'fa-calendar-times',
      titre: 'Interventions mal planifiées',
      probleme: 'Pas de planning clair, des techniciens déjà pris sur le même créneau.',
      solution: 'Chaque intervention est planifiée et affectée à un technicien, avec un avertissement en cas de conflit.',
    },
    {
      icone: 'fa-file-alt',
      titre: 'Aucun rapport écrit',
      probleme: 'Rien ne prouve ce qui a été fait chez le client.',
      solution: 'Le technicien rédige son rapport depuis son téléphone, avec photos, et le rapport s\'exporte en PDF.',
    },
    {
      icone: 'fa-history',
      titre: 'Aucun historique par client',
      probleme: 'Impossible de retrouver ce qui a été fait lors des visites précédentes.',
      solution: 'L\'historique des interventions est conservé par client et par équipement.',
    },
    {
      icone: 'fa-file-invoice-dollar',
      titre: 'Factures et paiements mal suivis',
      probleme: 'Des devis et des factures faits à la main, des impayés oubliés.',
      solution: 'Devis et factures PDF propres, paiements enregistrés, solde et impayés calculés automatiquement.',
    },
    {
      icone: 'fa-chart-line',
      titre: 'Aucune vue d\'ensemble',
      probleme: 'Le gérant ne sait pas où en est son activité sans tout recompter.',
      solution: 'Un tableau de bord simple : interventions, retards et impayés.',
    },
  ];

  /** Chiffres clés tirés du cahier des charges MVP */
  readonly chiffres = [
    { icone: 'fa-route', valeur: '6', texte: 'Statuts d\'intervention, de la demande à la validation' },
    { icone: 'fa-file-pdf', valeur: '4', texte: 'Documents PDF : devis, facture, reçu de paiement, rapport' },
    { icone: 'fa-money-bill-wave', valeur: '4', texte: 'Modes de paiement : espèces, Mobile Money, virement, chèque' },
    { icone: 'fa-chart-pie', valeur: '5', texte: 'Indicateurs du tableau de bord' },
  ];


  /** Le parcours d'une prestation (processus principal, section 7) */
  readonly parcours = [
    { titre: 'Le client appelle', texte: 'La secrétaire retrouve ou crée la fiche client, puis enregistre la demande.' },
    { titre: 'Planification', texte: 'Elle planifie l\'intervention et affecte un technicien.' },
    { titre: 'Mission sur le terrain', texte: 'Le technicien voit sa mission et met à jour les statuts : je pars, je suis arrivé, commencer, terminer.' },
    { titre: 'Rapport', texte: 'Il soumet son rapport avec diagnostic, travaux, pièces et photos.' },
    { titre: 'Validation et facture', texte: 'Le gérant ou la secrétaire valide, puis crée la facture ou transforme le devis accepté.' },
    { titre: 'Paiement', texte: 'Le paiement est enregistré et le solde est mis à jour automatiquement.' },
    { titre: 'Historique', texte: 'L\'intervention reste dans l\'historique du client et de l\'équipement.' },
  ];

  /** Toutes les fonctionnalités du MVP (section 6 du cahier des charges) */
  readonly modules: Module[] = [
    {
      id: 'entreprise', icone: 'fa-building', titre: 'Entreprise et abonnement',
      resume: 'Inscrivez votre entreprise et démarrez sans aide technique.',
      points: [
        'Inscription de l\'entreprise (nom, secteur, téléphone, e-mail, ville) et création du compte gérant',
        'Essai gratuit de 14 jours',
        'Profil : logo, adresse, numéro fiscal, mentions légales de facturation, conditions de prestation',
        'Devise FCFA',
        'Abonnement payé par Mobile Money',
        'Compte en lecture seule si l\'abonnement expire : les données ne sont jamais supprimées',
      ],
    },
    {
      id: 'clients', icone: 'fa-address-book', titre: 'Clients',
      resume: 'Une fiche complète et un historique par client.',
      points: [
        'Fiche : nom, type (particulier ou entreprise), téléphone, WhatsApp, e-mail facultatif, adresses, notes',
        'Recherche rapide par nom ou numéro de téléphone',
        'Historique des demandes, interventions, devis, factures et paiements',
        'Détection des doublons par numéro de téléphone',
      ],
    },
    {
      id: 'equipements', icone: 'fa-snowflake', titre: 'Équipements',
      resume: 'Gardez la trace de chaque équipement du client.',
      points: [
        'Équipement lié au client : type, marque, modèle, emplacement',
        'Numéro de série et date d\'installation facultatifs',
        'Historique des interventions par équipement',
      ],
    },
    {
      id: 'services', icone: 'fa-concierge-bell', titre: 'Catalogue de services',
      resume: 'Vos prestations et vos prix indicatifs, prêts à l\'emploi.',
      points: [
        'Liste des services proposés avec un prix indicatif (entretien, dépannage, installation…)',
        'Modifiable par le gérant',
        'Utilisé pour pré-remplir les devis',
      ],
    },
    {
      id: 'interventions', icone: 'fa-tools', titre: 'Demandes et interventions',
      resume: 'Un cycle complet, suivi du début à la fin.',
      points: [
        'Statuts : nouvelle, planifiée, en cours, terminée, validée, annulée',
        'Client, équipement, adresse, type de service, description, priorité normale ou urgente',
        'Date et heure prévues, technicien affecté',
        'Avertissement si un technicien est déjà affecté sur le même créneau',
        'Motif obligatoire en cas d\'annulation',
        'Historique de chaque changement de statut (qui, quand)',
      ],
    },
    {
      id: 'planning', icone: 'fa-calendar-alt', titre: 'Planning',
      resume: 'Visualisez qui fait quoi, et quand.',
      points: [
        'Liste filtrable par date, technicien et statut',
        'Vue calendrier simple : jour et semaine',
        'Vue « mes missions du jour » pour chaque technicien',
      ],
    },
    {
      id: 'mobile', icone: 'fa-mobile-alt', titre: 'Application mobile du technicien',
      resume: 'Tout ce qu\'il faut sur le terrain, dans la poche.',
      points: [
        'Connexion par téléphone ou e-mail et mot de passe',
        'Missions du jour et à venir',
        'Détail de la mission : client, appel direct, adresse ouverte dans Google Maps, équipement, description',
        'Boutons de progression : « Je pars », « Je suis arrivé », « Commencer », « Terminer »',
        'Rapport : diagnostic, travaux, pièces utilisées, observations, signature du client facultative',
        'Photos avant et après, compressées automatiquement',
        'Hors connexion (limité) : missions déjà chargées consultables, rapport rempli sans réseau puis envoyé au retour de la connexion',
      ],
    },
    {
      id: 'rapport', icone: 'fa-clipboard-check', titre: 'Rapport d\'intervention',
      resume: 'Un rapport propre, généré sans ressaisie.',
      points: [
        'Généré automatiquement à partir de la saisie du technicien',
        'Export PDF avec le logo de l\'entreprise',
        'Lié à l\'intervention et à l\'historique du client',
      ],
    },
    {
      id: 'devis', icone: 'fa-file-signature', titre: 'Devis',
      resume: 'Des devis professionnels en quelques clics.',
      points: [
        'Création depuis une intervention ou un client',
        'Lignes : service ou texte libre, quantité, prix, remise ; total en FCFA',
        'Statuts : brouillon, envoyé, accepté, refusé',
        'PDF avec logo, conditions et durée de validité',
        'Devis accepté transformé en facture en un clic',
      ],
    },
    {
      id: 'factures', icone: 'fa-file-invoice-dollar', titre: 'Factures et paiements',
      resume: 'Facturez, encaissez et suivez les soldes.',
      points: [
        'Facture créée depuis une intervention ou un devis, lignes modifiables',
        'Numérotation automatique et sans trou, par entreprise',
        'Statuts : brouillon, émise, payée partiellement, payée, annulée',
        'Une facture émise n\'est plus modifiable : on l\'annule et on en crée une nouvelle',
        'Paiements : espèces, Mobile Money, virement ou chèque, avec date et référence',
        'Calcul automatique du solde restant et liste des impayés avec ancienneté',
        'Facture et reçu de paiement en PDF, partageables par lien ou WhatsApp',
      ],
    },
    {
      id: 'dashboard', icone: 'fa-chart-pie', titre: 'Tableau de bord',
      resume: '5 indicateurs pour piloter votre activité.',
      points: [
        'Interventions du jour et de la semaine',
        'Interventions en retard',
        'Interventions terminées sur le mois',
        'Chiffre d\'affaires facturé et encaissé sur le mois',
        'Montant total des impayés',
      ],
    },
    {
      id: 'notifications', icone: 'fa-bell', titre: 'Notifications',
      resume: 'Soyez prévenu sans relances manuelles.',
      points: [
        'Notifications dans l\'application',
        'Partage des documents au client par lien WhatsApp',
      ],
    },
  ];

  /** Rôles (section 5) */
  readonly roles = [
    {
      icone: 'fa-user-tie', titre: 'Gérant', resume: "Configure l'entreprise, crée les utilisateurs et accède à toutes les données.",
      points: ['Configure l\'entreprise (logo, coordonnées, mentions, FCFA)', 'Crée les utilisateurs', 'Accède à toutes les données de son entreprise'],
    },
    {
      icone: 'fa-user-edit', titre: 'Secrétaire', resume: "Gère clients, interventions, planning, devis, factures et paiements.",
      points: ['Crée clients, demandes et interventions', 'Affecte les techniciens et planifie', 'Gère devis, factures et paiements'],
    },
    {
      icone: 'fa-hard-hat', titre: 'Technicien', resume: "Ne voit que ses missions, jamais les prix ni les factures.",
      points: ['Ne voit que ses missions', 'Met à jour statuts, diagnostic, photos et rapport', 'Ne voit ni les prix ni les factures'],
    },
  ];

  /** Règles de gestion et sécurité (sections 8 et 11) */
  readonly garanties = [
    { icone: 'fa-lock', titre: 'Données isolées', texte: 'Aucune entreprise ne peut voir les données d\'une autre.' },
    { icone: 'fa-history', titre: 'Actions historisées', texte: 'Création, changement de statut, paiement et annulation sont enregistrés.' },
    { icone: 'fa-ban', titre: 'Factures protégées', texte: 'Une facture émise n\'est jamais modifiée ni supprimée, seulement annulée.' },
    { icone: 'fa-check-double', titre: 'Validation contrôlée', texte: 'Une intervention ne peut être validée qu\'une fois son rapport soumis.' },
    { icone: 'fa-shield-alt', titre: 'Sécurité', texte: 'Mots de passe hachés, HTTPS et droits contrôlés à chaque requête.' },
    { icone: 'fa-database', titre: 'Sauvegardes', texte: 'Sauvegarde quotidienne automatique de la base de données.' },
  ];

  /** Évolutions prévues (section 13) */
  readonly aVenir = [
    'Espace client en ligne',
    'Contrats de maintenance et rappels d\'entretien',
    'Garanties',
    'Gestion de stock et fournisseurs',
    'Suivi des dépenses et de la rentabilité',
    'Module de réclamations',
    'SMS et WhatsApp automatiques',
    'Rôle de superviseur et permissions détaillées',
    'Plusieurs offres tarifaires et statistiques avancées',
    'Autres secteurs : électricité, plomberie, solaire, informatique',
    'Application iOS et mode hors connexion complet',
  ];

}
