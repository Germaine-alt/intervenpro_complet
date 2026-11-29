export type TypeRecherche =
  | 'intervention'
  | 'client'
  | 'equipement'
  | 'devis'
  | 'facture'
  | 'paiement'
  | 'service'
  | 'technicien';

export interface RechercheItem {
  id: number;
  titre: string;
  sous_titre: string;
  badge: string;
  /** Texte à pré-remplir dans la page liste de destination. */
  terme: string;
}

export interface RechercheGroupe {
  type: TypeRecherche;
  label: string;
  items: RechercheItem[];
}

export interface RechercheReponse {
  q: string;
  total: number;
  groupes: RechercheGroupe[];
}

export interface RechercheResultatPlat extends RechercheItem {
  type: TypeRecherche;
}
