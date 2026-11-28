export type StatutIntervention =
  | 'nouvelle'
  | 'planifiee'
  | 'en_cours'
  | 'terminee'
  | 'validee'
  | 'annulee';

export type PrioriteIntervention = 'normale' | 'urgente';
export type TypePhotoIntervention = 'avant' | 'apres' | 'autre';

export interface HistoriqueStatutIntervention {
  id: number;
  ancien_statut: string;
  nouveau_statut: string;
  utilisateur: number | null;
  commentaire: string;
  created_at: string;
}

export interface PieceUtilisee {
  id?: number;
  designation: string;
  quantite: number;
  prix_unitaire: number | null; // Entier FCFA (invisible pour le technicien)
}

export interface PhotoIntervention {
  id: number;
  uuid_client: string;
  type: TypePhotoIntervention;
  fichier: string;
  taille_octets: number | null;
  legende: string;
  created_at: string;
}

export interface RapportIntervention {
  id: number;
  uuid_client: string;
  intervention: number;
  technicien: number;
  diagnostic: string;
  travaux_realises: string;
  observations: string;
  signature: string | null;
  redige_le: string | null;
  soumis_le: string | null;
  pdf: string | null;
  pieces?: PieceUtilisee[];
  photos?: PhotoIntervention[];
}

export interface Intervention {
  id: number;
  numero: string; // ex: INT-2026-0001
  client: number;
  equipement: number | null;
  adresse: number | null;
  service: number | null;
  description_probleme: string;
  priorite: PrioriteIntervention;
  statut: StatutIntervention;
  date_prevue: string | null;
  duree_prevue_min: number | null;
  technicien: number | null;
  motif_annulation: string;
  // Progression terrain
  depart_le: string | null;
  arrivee_le: string | null;
  debut_le: string | null;
  fin_le: string | null;
  // Validation
  valide_par: number | null;
  valide_le: string | null;
  cree_par: number;
  rapport?: RapportIntervention | null;
  historique?: HistoriqueStatutIntervention[];
  created_at?: string;
  updated_at?: string;
}

// --- Payloads pour création / actions ---

export interface InterventionCreateRequest {
  client: number;
  equipement?: number | null;
  adresse?: number | null;
  service?: number | null;
  description_probleme?: string;
  priorite?: PrioriteIntervention;
  date_prevue?: string | null;
  duree_prevue_min?: number | null;
  technicien?: number | null;
}

export interface AnnulationInterventionRequest {
  motif: string;
}
