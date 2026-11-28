export type StatutEntreprise = 'essai' | 'actif' | 'expire' | 'suspendu';
export type RoleUtilisateur = 'super_admin' | 'gerant' | 'secretaire' | 'technicien';
export type StatutPaiementAbo = 'en_attente' | 'confirme' | 'echoue' | 'manuel';

export interface Entreprise {
  id: number;
  nom: string;
  secteur: string;
  telephone: string;
  email: string;
  ville: string;
  adresse: string;
  logo: string | null;
  numero_fiscal: string;
  mentions_facture: string;
  conditions_prestation: string;
  devise: string; // 'XOF'
  statut: StatutEntreprise;
  date_fin_essai: string | null;
  date_fin_abonnement: string | null;
  lecture_seule?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface Utilisateur {
  id: number;
  entreprise: number | Entreprise | null;
  identifiant: string; // téléphone ou e-mail
  nom: string;
  prenom: string;
  telephone: string;
  email: string;
  role: RoleUtilisateur;
  is_active: boolean;
  derniere_connexion?: string | null;
  created_at?: string;
}

export interface PlanAbonnement {
  id: number;
  nom: string;
  prix_mensuel: number; // Entier FCFA
  duree_essai_jours: number;
  actif: boolean;
}

export interface PaiementAbonnement {
  id: number;
  entreprise: number;
  plan: number | null;
  montant: number;
  mode: string;
  reference_passerelle: string | null;
  statut: StatutPaiementAbo;
  periode_debut: string | null;
  periode_fin: string | null;
  date_paiement: string | null;
  created_at?: string;
}

// --- Payloads pour les requêtes d'authentification ---

export interface LoginRequest {
  identifiant: string;
  password: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
}


export interface InscriptionEntrepriseRequest {
  nom_entreprise: string;
  secteur: string;
  telephone: string;
  email: string;
  ville: string;
  gerant_nom: string;
  gerant_prenom: string;
  identifiant: string;
  password: string;
}

export interface InscriptionResponse {
  utilisateur: Utilisateur;
  entreprise: Partial<Entreprise>;
  tokens: LoginResponse;
}
