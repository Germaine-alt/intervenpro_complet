import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { Entreprise, Utilisateur } from '../../models/auth.model';
import { PaginatedResponse } from '../client/client.service';

@Injectable({
  providedIn: 'root',
})
export class EntrepriseService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getEntreprise() {
    return this.http.get<Entreprise>(`${this.apiUrl}/entreprise/profil/`);
  }

  updateEntreprise(payload: FormData | Partial<Entreprise>) {
    return this.http.patch<Entreprise>(`${this.apiUrl}/entreprise/profil/`, payload);
  }

  getUtilisateurs(role?: string) {
    let params = new HttpParams().set('page_size', '200');
    if (role) {
      params = params.set('role', role);
    }
    return this.http.get<PaginatedResponse<Utilisateur>>(`${this.apiUrl}/utilisateurs/`, {
      params,
    });
  }

  createUtilisateur(payload: {
    nom: string;
    prenom?: string;
    identifiant: string;
    telephone?: string;
    email?: string;
    role: 'secretaire' | 'technicien';
    password: string;
  }) {
    return this.http.post<Utilisateur>(`${this.apiUrl}/utilisateurs/`, payload);
  }

  updateUtilisateur(id: number, payload: Partial<Utilisateur>) {
    return this.http.patch<Utilisateur>(`${this.apiUrl}/utilisateurs/${id}/`, payload);
  }

  reinitialiserMotDePasseUtilisateur(id: number) {
    return this.http.post<{ mot_de_passe_temporaire: string; detail: string }>(
      `${this.apiUrl}/utilisateurs/${id}/reinitialiser-mot-de-passe/`,
      {}
    );
  }
}
