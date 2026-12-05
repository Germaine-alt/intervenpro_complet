import { StatutEntreprise, StatutPaiementAbo } from './auth.model';

export interface SuperAdminKpis {
  total: number;
  actives: number;
  essai: number;
  suspendues_ou_expirees: number;
}

export interface PointEvolution {
  mois: string; // 'YYYY-MM'
  total: number;
}

export interface DerniereInscription {
  id: number;
  nom: string;
  responsable: string | null;
  created_at: string;
  statut: StatutEntreprise;
}

export interface EvenementRecent {
  type: 'inscription' | 'renouvellement' | 'suspendre' | 'activer' | 'prolonger';
  texte: string;
  date: string;
}

export interface SuperAdminDashboard {
  kpis: SuperAdminKpis;
  repartition: { actives: number; essai: number; suspendues_ou_expirees: number };
  evolution_inscriptions: PointEvolution[];
  dernieres_inscriptions: DerniereInscription[];
  evenements_recents: EvenementRecent[];
}

export interface EntrepriseAdmin {
  id: number;
  nom: string;
  secteur: string;
  ville: string;
  email: string;
  telephone: string;
  statut: StatutEntreprise;
  date_fin_essai: string | null;
  date_fin_abonnement: string | null;
  created_at: string;
  responsable: string | null;
  nb_utilisateurs: number;
  nb_interventions: number;
}

export type ActionEntreprise = 'activer' | 'suspendre' | 'prolonger';

export interface PlanAdmin {
  id: number;
  nom: string;
  prix_mensuel: number;
  duree_essai_jours: number;
  actif: boolean;
  nb_entreprises: number;
}

export interface PaiementAbonnementAdmin {
  id: number;
  entreprise: number;
  entreprise_nom: string;
  plan: number | null;
  plan_nom: string | null;
  montant: number;
  mode: string;
  reference_passerelle: string | null;
  statut: StatutPaiementAbo;
  periode_debut: string | null;
  periode_fin: string | null;
  date_paiement: string | null;
  created_at: string;
}