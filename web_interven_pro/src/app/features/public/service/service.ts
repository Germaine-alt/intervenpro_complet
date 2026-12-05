import { Component, ViewEncapsulation, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

interface Fonction {
  titre: string;
  texte: string;
  /** Tracé SVG (viewBox 24x24) de l'icône. */
  icone: string;
}

interface Etape {
  titre: string;
  texte: string;
}

@Component({
  imports: [RouterLink],
  selector: 'app-service',
  styleUrl: './service.css',
  templateUrl: './service.html',
  encapsulation: ViewEncapsulation.None,
})
export class Service {
  readonly fonctions: Fonction[] = [
    {
      titre: 'Devis et factures',
      texte: 'Des documents PDF professionnels, avec votre logo et vos coordonnées, envoyés à vos clients.',
      icone: 'M14 3H6a2 2 0 00-2 2v14a2 2 0 002 2h12a2 2 0 002-2V9zM14 3v6h6M8 13h8M8 17h8',
    },
    {
      titre: 'Paiements',
      texte: 'Espèces, TMoney, Flooz, virement ou chèque, avec paiements partiels et suivi des soldes.',
      icone: 'M3 6h18a1 1 0 011 1v10a1 1 0 01-1 1H3a1 1 0 01-1-1V7a1 1 0 011-1zM2 10h20M6 15h4',
    },
    {
      titre: 'Planning et affectations',
      texte: 'Vues par jour, semaine et technicien, avec alerte en cas de conflit d\'horaires.',
      icone: 'M5 4h14a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2zM16 2v4M8 2v4M3 10h18',
    },
    {
      titre: 'Notifications',
      texte: 'Responsables, techniciens et clients sont prévenus au bon moment, sans relances manuelles.',
      icone: 'M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 01-3.4 0',
    },
    {
      titre: 'Tableaux de bord et rapports',
      texte: 'Chiffre d\'affaires, encaissements, impayés et performance des techniciens, sur vos données réelles.',
      icone: 'M12 20V10M18 20V4M6 20v-4',
    },
    {
      titre: 'Sécurité et sauvegardes',
      texte: 'Connexion sécurisée, données isolées par entreprise et sauvegardes automatiques.',
      icone: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10zM9 12l2 2 4-4',
    },
  ];

  readonly etapes: Etape[] = [
    {
      titre: 'Du client à l\'intervention',
      texte: 'Réception de la demande, diagnostic, devis, planification et affectation du technicien, avec notification automatique.',
    },
    {
      titre: 'Sur le terrain',
      texte: 'Le technicien signale son départ et son arrivée, réalise le diagnostic, ajoute ses photos et rédige son rapport.',
    },
    {
      titre: 'Facturation et encaissement',
      texte: 'Après validation de l\'intervention, la facture est générée, envoyée et suivie jusqu\'au paiement complet.',
    },
    {
      titre: 'Pilotage de l\'activité',
      texte: 'Le tableau de bord rassemble interventions en cours, retards, montants encaissés et services les plus demandés.',
    },
  ];

  readonly onglet = signal(0);

  choisir(index: number): void {
    this.onglet.set(index);
  }
}