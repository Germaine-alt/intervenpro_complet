import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { skip } from 'rxjs';
import { ClientService } from '../../../core/services/client/client.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Client, Equipement } from '../../../core/models/client.model';
import { Intervention } from '../../../core/models/intervention.model';
import { Facture } from '../../../core/models/facturation.model';

@Component({
  selector: 'app-client-list',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './client-list.html',
  styleUrl: './client-list.css',
})
export class ClientList implements OnInit {
  private clientService = inject(ClientService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);
  private route = inject(ActivatedRoute);

  clients = signal<Client[]>([]);
  selectedClient = signal<Client | null>(null);
  clientEquipements = signal<Equipement[]>([]);
  clientInterventions = signal<Intervention[]>([]);
  clientFactures = signal<Facture[]>([]);

  searchTerm = signal('');
  isLoading = signal(true);
  isSaving = signal(false);

  // Modale Création / Édition
  showModal = signal(false);
  editingClientId = signal<number | null>(null);

  clientForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    type: ['particulier' as 'particulier' | 'entreprise', [Validators.required]],
    telephone: ['', [Validators.required]],
    whatsapp: [''],
    email: ['', [Validators.email]],
    notes: [''],
    adresse: [''],
    quartier: [''],
    ville: ['Lomé'],
  });

  entreprisesCount = computed(() => this.clients().filter((c) => c.type === 'entreprise').length);
  particuliersCount = computed(() => this.clients().filter((c) => c.type === 'particulier').length);

  selectedClientImpayes = computed(() => {
    return this.clientFactures()
      .filter((f) => f.statut === 'emise' || f.statut === 'payee_partiellement')
      .reduce((acc, f) => acc + (f.montant_total - f.montant_paye), 0);
  });

  constructor() {
    // Recherche globale (barre du haut) : /clients?q=... alors que la page est déjà ouverte
    this.route.queryParamMap.pipe(skip(1), takeUntilDestroyed()).subscribe((p) => {
      const q = p.get('q');
      if (q) {
        this.searchTerm.set(q);
        this.selectedClient.set(null);
        this.chargerClients();
      }
    });
  }

  ngOnInit() {
    const q = this.route.snapshot.queryParamMap.get('q');
    if (q) this.searchTerm.set(q);
    this.chargerClients();
  }

  chargerClients() {
    this.isLoading.set(true);
    this.clientService.getClients(this.searchTerm()).subscribe({
      next: (res) => {
        this.isLoading.set(false);
        const list = res.results || [];
        this.clients.set(list);
        if (list.length > 0 && !this.selectedClient()) {
          this.selectionnerClient(list[0]);
        } else if (this.selectedClient()) {
          const updated = list.find((c) => c.id === this.selectedClient()!.id);
          if (updated) this.selectionnerClient(updated);
        }
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Impossible de charger la liste des clients.');
      },
    });
  }

  onSearch(value: string) {
    this.searchTerm.set(value);
    this.chargerClients();
  }

  selectionnerClient(client: Client) {
    this.selectedClient.set(client);
    this.clientService.getDetailsClient(client.id).subscribe({
      next: ({ equipements, interventions, factures }) => {
        this.clientEquipements.set(equipements.results || []);
        this.clientInterventions.set(interventions.results || []);
        this.clientFactures.set(factures.results || []);
      },
    });
  }

  ouvrirModalCreation() {
    this.editingClientId.set(null);
    this.clientForm.reset({
      nom: '',
      type: 'particulier',
      telephone: '',
      whatsapp: '',
      email: '',
      notes: '',
      adresse: '',
      quartier: '',
      ville: 'Lomé',
    });
    this.showModal.set(true);
  }

  ouvrirModalEdition(client: Client) {
    this.editingClientId.set(client.id);
    const adr = client.adresses?.[0];
    this.clientForm.reset({
      nom: client.nom,
      type: client.type,
      telephone: client.telephone,
      whatsapp: client.whatsapp || '',
      email: client.email || '',
      notes: client.notes || '',
      adresse: adr?.adresse || '',
      quartier: adr?.quartier || '',
      ville: adr?.ville || 'Lomé',
    });
    this.showModal.set(true);
  }

  fermerModal() {
    this.showModal.set(false);
  }

  sauvegarderClient() {
    if (this.clientForm.invalid) {
      this.clientForm.markAllAsTouched();
      this.toastService.warning('Veuillez renseigner au moins le nom et le téléphone.');
      return;
    }

    this.isSaving.set(true);
    const val = this.clientForm.getRawValue();
    const payload = {
      nom: val.nom,
      type: val.type,
      telephone: val.telephone,
      whatsapp: val.whatsapp || val.telephone,
      email: val.email,
      notes: val.notes,
      adresses:
        val.adresse || val.quartier
          ? [
              {
                libelle: 'Principale',
                adresse: val.adresse,
                quartier: val.quartier,
                ville: val.ville || 'Lomé',
                principale: true,
              },
            ]
          : [],
    };

    const editId = this.editingClientId();
    const request$ = editId
      ? this.clientService.updateClient(editId, payload)
      : this.clientService.createClient(payload);

    request$.subscribe({
      next: (saved) => {
        this.isSaving.set(false);
        this.showModal.set(false);
        this.toastService.success(
          editId ? 'Client mis à jour avec succès.' : 'Nouveau client ajouté avec succès.'
        );
        this.selectedClient.set(saved);
        this.chargerClients();
      },
      error: (err) => {
        this.isSaving.set(false);
        const telErr = Array.isArray(err.error?.telephone)
          ? err.error.telephone[0]
          : err.error?.telephone;
        const detail = telErr || err.error?.detail || 'Erreur lors de l’enregistrement.';
        this.toastService.error(detail);
      },
    });
  }

  supprimerClient(client: Client) {
    if (!confirm(`Voulez-vous vraiment supprimer le client « ${client.nom} » ?`)) return;

    this.clientService.deleteClient(client.id).subscribe({
      next: () => {
        this.toastService.success('Client supprimé.');
        if (this.selectedClient()?.id === client.id) {
          this.selectedClient.set(null);
        }
        this.chargerClients();
      },
      error: (err) => {
        this.toastService.warning(
          err.error?.detail || 'Ce client a un historique et ne peut pas être supprimé.'
        );
      },
    });
  }

  getInitials(nom: string): string {
    return nom
      .split(' ')
      .map((n) => n[0])
      .slice(0, 2)
      .join('')
      .toUpperCase();
  }

  getAdresseResume(client: Client): string {
    const adr = client.adresses?.[0];
    if (!adr) return 'Adresse non renseignée';
    return [adr.quartier, adr.ville].filter(Boolean).join(', ') || adr.adresse;
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant || 0) + ' F';
  }

  formatDateCourte(dateIso?: string | null): string {
    if (!dateIso) return '';
    return new Date(dateIso).toLocaleDateString('fr-FR', { day: '2-digit', month: 'short' });
  }
}
