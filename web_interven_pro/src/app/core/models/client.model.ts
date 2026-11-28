export type TypeClient = 'particulier' | 'entreprise';

export interface AdresseClient {
  id?: number;
  client?: number;
  libelle: string;
  adresse: string;
  quartier: string;
  ville: string;
  latitude?: number | null;
  longitude?: number | null;
  principale: boolean;
}

export interface Equipement {
  id: number;
  client: number;
  adresse: number | null;
  type: string; // split, cassette, chambre froide...
  marque: string;
  modele: string;
  numero_serie: string;
  emplacement: string;
  date_installation: string | null;
  created_at?: string;
}

export interface Client {
  id: number;
  nom: string;
  type: TypeClient;
  telephone: string;
  whatsapp: string;
  email: string;
  notes: string;
  adresses?: AdresseClient[];
  equipements?: Equipement[];
  created_at?: string;
  updated_at?: string;
}

// --- Payloads pour création / modification ---

export interface ClientCreateRequest {
  nom: string;
  type: TypeClient;
  telephone: string;
  whatsapp?: string;
  email?: string;
  notes?: string;
  adresses?: AdresseClient[];
}
