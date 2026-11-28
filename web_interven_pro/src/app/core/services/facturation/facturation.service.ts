import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import {
  Devis,
  Facture,
  LigneDocument,
  Paiement,
  PaiementCreateRequest,
} from '../../models/facturation.model';
import { PaginatedResponse } from '../client/client.service';

@Injectable({
  providedIn: 'root',
})
export class FacturationService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  // --- DEVIS ---

  getDevis(statut = '') {
    let params = new HttpParams().set('ordering', '-created_at');
    if (statut) params = params.set('statut', statut);
    return this.http.get<PaginatedResponse<Devis>>(`${this.apiUrl}/devis/`, { params });
  }

  getDevisById(id: number) {
    return this.http.get<Devis>(`${this.apiUrl}/devis/${id}/`);
  }

  createDevis(payload: {
    client: number;
    intervention?: number | null;
    date_validite?: string | null;
    conditions?: string;
    lignes: LigneDocument[];
  }) {
    return this.http.post<Devis>(`${this.apiUrl}/devis/`, payload);
  }

  changerStatutDevis(id: number, action: 'envoyer' | 'accepter' | 'refuser') {
    return this.http.post<Devis>(`${this.apiUrl}/devis/${id}/${action}/`, {});
  }

  transformerDevisEnFacture(id: number) {
    return this.http.post<Facture>(`${this.apiUrl}/devis/${id}/transformer-en-facture/`, {});
  }

  telechargerDevisPdf(id: number) {
    return this.http.get(`${this.apiUrl}/devis/${id}/pdf/`, { responseType: 'blob' });
  }

  // --- FACTURES ---

  getFactures(statut = '') {
    let params = new HttpParams().set('ordering', '-created_at');
    if (statut) params = params.set('statut', statut);
    return this.http.get<PaginatedResponse<Facture>>(`${this.apiUrl}/factures/`, { params });
  }

  getFactureById(id: number) {
    return this.http.get<Facture>(`${this.apiUrl}/factures/${id}/`);
  }

  emettreFacture(id: number) {
    return this.http.post<Facture>(`${this.apiUrl}/factures/${id}/emettre/`, {});
  }

  annulerFacture(id: number, motif: string) {
    return this.http.post<Facture>(`${this.apiUrl}/factures/${id}/annuler/`, { motif });
  }

  telechargerFacturePdf(id: number) {
    return this.http.get(`${this.apiUrl}/factures/${id}/pdf/`, { responseType: 'blob' });
  }

  // --- PAIEMENTS ---

  getPaiements() {
    return this.http.get<PaginatedResponse<Paiement>>(
      `${this.apiUrl}/paiements/?ordering=-date_paiement`
    );
  }

  enregistrerPaiement(factureId: number, payload: PaiementCreateRequest) {
    return this.http.post<Paiement>(
      `${this.apiUrl}/factures/${factureId}/paiements/`,
      payload
    );
  }

  telechargerRecuPdf(paiementId: number) {
    return this.http.get(`${this.apiUrl}/paiements/${paiementId}/recu-pdf/`, {
      responseType: 'blob',
    });
  }
}
