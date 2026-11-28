export interface NotificationApp {
  id: number;
  utilisateur: number;
  titre: string;
  message: string;
  type_objet: string; // 'intervention', 'facture'...
  objet_id: number | null;
  lue: boolean;
  created_at: string;
}
