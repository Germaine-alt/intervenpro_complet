import { Component, ViewEncapsulation, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

interface Offre {
  nom: string;
  accroche: string;
  /** Prix mensuel en FCFA. Laisser null tant que le tarif n'est pas fixé. */
  prix: number | null;
  points: string[];
}

interface Question {
  titre: string;
  reponse: string;
}

@Component({
  imports: [RouterLink],
  selector: 'app-tarif',
  styleUrl: './tarif.css',
  templateUrl: './tarif.html',
  encapsulation: ViewEncapsulation.None,
})
export class Tarif {
  readonly plans: Offre[] = [
    {
      nom: 'Starter',
      accroche: 'Pour démarrer avec une petite équipe.',
      prix: 10000,
      points: ['Nombre d\'utilisateurs limité', 'Gestion des clients', 'Demandes et interventions'],
    },
    {
      nom: 'Standard',
      accroche: 'Pour organiser et facturer vos interventions.',
      prix: 20000,
      points: [
        'Plus d\'utilisateurs',
        'Tout Starter',
        'Planning des interventions',
        'Rapports d\'intervention',
        'Devis et factures',
      ],
    },
    {
      nom: 'Business',
      accroche: 'Pour piloter toute votre activité.',
      prix: 30000,
      points: [
        'Nombre d\'utilisateurs personnalisable',
        'Tout Standard',
        'Toutes les fonctionnalités',
        'Statistiques avancées',
      ],
    },
  ];

  readonly questions: Question[] = [
    {
      titre: 'Comment payer l\'abonnement ?',
      reponse: 'Le paiement se fait par Mobile Money. L\'accès est activé ou renouvelé une fois le paiement confirmé.',
    },
    {
      titre: 'Puis-je changer d\'offre ?',
      reponse: 'Oui. Le changement d\'offre est possible depuis votre compte, tout comme l\'annulation du renouvellement.',
    },
    {
      titre: 'Que comprend l\'essai gratuit ?',
      reponse: '14 jours pour tester IntervenPro avec votre équipe, avant de choisir votre offre.',
    },
    {
      titre: 'Mes données sont-elles protégées ?',
      reponse: 'Chaque entreprise dispose d\'un espace indépendant : vos données sont isolées de celles des autres entreprises et sauvegardées automatiquement.',
    },
  ];

  /** Index de la question ouverte (-1 = aucune). */
  readonly ouvert = signal(0);

  basculer(index: number): void {
    this.ouvert.set(this.ouvert() === index ? -1 : index);
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant) + ' FCFA';
  }
}