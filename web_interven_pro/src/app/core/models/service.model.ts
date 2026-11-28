export interface Service {
  id: number;
  nom: string;
  description: string;
  prix_indicatif: number | null; // Entier FCFA
  actif: boolean;
}
