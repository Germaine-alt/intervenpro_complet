export type StatutDevis = 'brouillon' | 'envoye' | 'accepte' | 'refuse';
export type StatutFacture = 'brouillon' | 'emise' | 'payee_partiellement' | 'payee' | 'annulee';
export type ModePaiement = 'especes' | 'mobile_money' | 'virement' | 'cheque';

export interface LigneDocument {
  id?: number;
  service: number | null;
  designation: string;
  quantite: number;
  prix_unitaire: number; // Entier FCFA
  remise_pct: number;
  total_ligne?: number;
  ordre?: number;
}

export interface Devis {
  id: number;
  numero: string; // ex: DEV-2026-0001
  client: number;
  intervention: number | null;
  statut: StatutDevis;
  date_emission: string | null;
  date_validite: string | null;
  montant_total: number;
  conditions: string;
  token_public: string | null;
  pdf: string | null;
  lignes: LigneDocument[];
  cree_par: number;
  created_at?: string;
  updated_at?: string;
}

export interface Paiement {
  id: number;
  facture: number;
  montant: number; // Entier FCFA
  mode: ModePaiement;
  date_paiement: string;
  reference: string;
  enregistre_par: number;
  created_at?: string;
}

export interface Facture {
  id: number;
  numero: string | null; // ex: FAC-2026-0001 (null tant que brouillon)
  client: number;
  intervention: number | null;
  devis: number | null;
  statut: StatutFacture;
  date_emission: string | null;
  date_echeance: string | null;
  montant_total: number;
  montant_paye: number;
  solde?: number;
  motif_annulation: string;
  annulee_le: string | null;
  token_public: string | null;
  pdf: string | null;
  lignes: LigneDocument[];
  paiements?: Paiement[];
  cree_par: number;
  created_at?: string;
  updated_at?: string;
}

// --- Payloads pour création / actions ---

export interface PaiementCreateRequest {
  montant: number;
  mode: ModePaiement;
  date_paiement?: string;
  reference?: string;
  confirmer_depassement?: boolean;
}
