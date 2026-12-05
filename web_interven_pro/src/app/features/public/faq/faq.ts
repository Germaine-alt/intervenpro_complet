import { Component, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

interface QuestionFaq {
  q: string;
  r: string;
}

interface GroupeFaq {
  titre: string;
  texte: string;
  questions: QuestionFaq[];
}

@Component({
  imports: [RouterLink],
  selector: 'app-faq',
  styleUrl: './faq.css',
  templateUrl: './faq.html',
})
export class Faq {
  readonly groupes: GroupeFaq[] = [
  {
    "titre": "Découvrir IntervenPro",
    "texte": "Ce qu'est la plateforme et à qui elle s'adresse.",
    "questions": [
      {
        "q": "Qu'est-ce qu'IntervenPro ?",
        "r": "IntervenPro est une plateforme en ligne pour les entreprises de services techniques. Elle centralise les demandes des clients, le planning, les techniciens, les devis, les factures et les paiements dans un seul outil."
      },
      {
        "q": "À qui s'adresse-t-elle ?",
        "r": "Aux petites et moyennes entreprises de services techniques : climatisation et froid, électricité, plomberie, informatique, énergie solaire, nettoyage, automobile, vidéosurveillance, maintenance industrielle, télécommunications et autres services."
      },
      {
        "q": "Sur quels appareils fonctionne-t-elle ?",
        "r": "Les responsables utilisent l'application web depuis Chrome, Firefox, Edge ou un navigateur mobile récent. Les techniciens utilisent l'application mobile, d'abord sur Android, puis sur iOS selon les besoins."
      },
      {
        "q": "Mes clients doivent-ils avoir un compte ?",
        "r": "Non. La création d'un compte client n'est pas obligatoire : vous pouvez gérer vos clients uniquement depuis votre espace d'administration."
      }
    ]
  },
  {
    "titre": "Utilisation au quotidien",
    "texte": "Techniciens, rôles, devis et documents.",
    "questions": [
      {
        "q": "Mes techniciens peuvent-ils travailler sans connexion ?",
        "r": "Oui, dans une certaine limite. L'application mobile permet de consulter les missions déjà synchronisées, de saisir les rapports et d'enregistrer des photos sans réseau. Tout est synchronisé automatiquement au retour de la connexion, sans doublons."
      },
      {
        "q": "Chacun voit-il toutes les informations ?",
        "r": "Non. Les rôles (gérant, secrétaire, responsable technique, technicien) et leurs permissions sont configurables. Un technicien ne voit que ses missions, et les droits financiers peuvent être limités."
      },
      {
        "q": "Faut-il un devis pour chaque intervention ?",
        "r": "Non. Le processus est flexible : une intervention simple peut être créée directement, sans diagnostic ni devis préalable."
      },
      {
        "q": "Puis-je l'adapter à mon métier ?",
        "r": "Oui. Vous configurez vos catégories de services, vos types d'intervention et les informations techniques de vos équipements."
      },
      {
        "q": "Quels documents puis-je générer ?",
        "r": "Des documents PDF avec votre logo et vos coordonnées : devis, factures, reçus de paiement, rapports d'intervention et bons de travail."
      }
    ]
  },
  {
    "titre": "Paiements et abonnement",
    "texte": "Encaisser vos clients et payer votre abonnement.",
    "questions": [
      {
        "q": "Quels paiements puis-je enregistrer pour mes clients ?",
        "r": "Espèces, TMoney, Flooz, virement bancaire et chèque, ainsi que d'autres moyens configurables. Une facture peut recevoir plusieurs paiements partiels."
      },
      {
        "q": "Comment payer l'abonnement ?",
        "r": "L'abonnement se paie par Mobile Money. L'accès est activé ou renouvelé une fois le paiement confirmé."
      },
      {
        "q": "Y a-t-il un essai gratuit ?",
        "r": "Oui, 14 jours pour tester IntervenPro avec votre équipe, avant de choisir votre offre."
      },
      {
        "q": "Puis-je changer d'offre ou arrêter ?",
        "r": "Oui. Le changement d'offre est possible, tout comme l'annulation du renouvellement de votre abonnement."
      }
    ]
  },
  {
    "titre": "Sécurité et données",
    "texte": "La protection des informations de votre entreprise.",
    "questions": [
      {
        "q": "Mes données sont-elles séparées de celles des autres entreprises ?",
        "r": "Oui. Chaque entreprise dispose d'un espace de travail indépendant, avec une isolation stricte des données."
      },
      {
        "q": "Mes données sont-elles sauvegardées ?",
        "r": "Oui. Les sauvegardes sont automatiques, stockées séparément du serveur principal, et leur restauration est testée régulièrement."
      },
      {
        "q": "Qui peut voir mes photos et mes documents ?",
        "r": "Les fichiers sont stockés dans un espace sécurisé et accessibles uniquement aux utilisateurs autorisés de votre entreprise."
      }
    ]
  }
];

  /** Question ouverte, sous la forme « groupe-question » (une seule à la fois). */
  readonly ouvert = signal<string>('0-0');

  estOuvert(g: number, i: number): boolean {
    return this.ouvert() === `${g}-${i}`;
  }

  basculer(g: number, i: number): void {
    const cle = `${g}-${i}`;
    this.ouvert.set(this.ouvert() === cle ? '' : cle);
  }
}
