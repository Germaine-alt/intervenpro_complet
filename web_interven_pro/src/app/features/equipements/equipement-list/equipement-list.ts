import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { skip } from 'rxjs';
import { EquipementService } from '../../../core/services/equipement/equipement.service';
import { ClientService } from '../../../core/services/client/client.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Client, Equipement } from '../../../core/models/client.model';

@Component({
  selector: 'app-equipement-list',
  imports: [ReactiveFormsModule],
  templateUrl: './equipement-list.html',
  styleUrl: './equipement-list.css',
})
export class EquipementList implements OnInit {
  private equipementService = inject(EquipementService);
  private clientService = inject(ClientService);
  private toastService = inject(ToastService);
  private route = inject(ActivatedRoute);
  private fb = inject(FormBuilder);

  equipements = signal<Equipement[]>([]);
  clients = signal<Client[]>([]);
  searchTerm = signal('');
  isLoading = signal(true);
  isSaving = signal(false);
  showModal = signal(false);
  editingId = signal<number | null>(null);

  equipementForm = this.fb.nonNullable.group({
    client: [0, [Validators.required, Validators.min(1)]],
    type: ['', [Validators.required]],
    marque: [''],
    modele: [''],
    numero_serie: [''],
    emplacement: [''],
    date_installation: [''],
  });

  // Filtre local instantané par marque, modèle, type ou numéro de série
  filteredEquipements = computed(() => {
    const q = this.searchTerm().toLowerCase().trim();
    if (!q) return this.equipements();
    return this.equipements().filter(
      (e) =>
        e.type.toLowerCase().includes(q) ||
        e.marque.toLowerCase().includes(q) ||
        e.modele.toLowerCase().includes(q) ||
        e.numero_serie.toLowerCase().includes(q) ||
        e.emplacement.toLowerCase().includes(q)
    );
  });

  constructor() {
    // Recherche globale (barre du haut) : /equipements?q=... alors que la page est déjà ouverte
    this.route.queryParamMap.pipe(skip(1), takeUntilDestroyed()).subscribe((p) => {
      const q = p.get('q');
      if (q) this.searchTerm.set(q);
    });
  }

  ngOnInit() {
    const q = this.route.snapshot.queryParamMap.get('q');
    if (q) this.searchTerm.set(q);
    this.chargerDonnees();
    // Si on arrive depuis "Ajouter équipement" d'une fiche client (?client=ID)
    const clientParam = Number(this.route.snapshot.queryParams['client']);
    if (clientParam) {
      this.ouvrirModalCreation(clientParam);
    }
  }

  chargerDonnees() {
    this.isLoading.set(true);
    this.clientService.getClients().subscribe((res) => this.clients.set(res.results || []));

    this.equipementService.getEquipements().subscribe({
      next: (res) => {
        this.isLoading.set(false);
        this.equipements.set(res.results || []);
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Impossible de charger les équipements.');
      },
    });
  }

  getClientNom(clientId: number): string {
    return this.clients().find((c) => c.id === clientId)?.nom || `Client #${clientId}`;
  }

  ouvrirModalCreation(defaultClientId = 0) {
    this.editingId.set(null);
    this.equipementForm.reset({
      client: defaultClientId,
      type: '',
      marque: '',
      modele: '',
      numero_serie: '',
      emplacement: '',
      date_installation: '',
    });
    this.showModal.set(true);
  }

  ouvrirModalEdition(eq: Equipement) {
    this.editingId.set(eq.id);
    this.equipementForm.reset({
      client: eq.client,
      type: eq.type,
      marque: eq.marque || '',
      modele: eq.modele || '',
      numero_serie: eq.numero_serie || '',
      emplacement: eq.emplacement || '',
      date_installation: eq.date_installation || '',
    });
    this.showModal.set(true);
  }

  sauvegarder() {
    if (this.equipementForm.invalid) {
      this.equipementForm.markAllAsTouched();
      this.toastService.warning('Sélectionnez un client et renseignez le type d’équipement.');
      return;
    }

    this.isSaving.set(true);
    const raw = this.equipementForm.getRawValue();
    const payload: Partial<Equipement> = {
      ...raw,
      date_installation: raw.date_installation || null,
    };

    const id = this.editingId();
    const req$ = id
      ? this.equipementService.updateEquipement(id, payload)
      : this.equipementService.createEquipement(payload);

    req$.subscribe({
      next: () => {
        this.isSaving.set(false);
        this.showModal.set(false);
        this.toastService.success(id ? 'Équipement mis à jour.' : 'Équipement ajouté.');
        this.chargerDonnees();
      },
      error: () => {
        this.isSaving.set(false);
        this.toastService.error('Erreur lors de l’enregistrement.');
      },
    });
  }

  supprimer(eq: Equipement) {
    if (!confirm(`Supprimer l'équipement « ${eq.type} ${eq.marque} » ?`)) return;
    this.equipementService.deleteEquipement(eq.id).subscribe({
      next: () => {
        this.toastService.success('Équipement supprimé.');
        this.chargerDonnees();
      },
      error: (err) =>
        this.toastService.warning(err.error?.detail || 'Suppression impossible (historique lié).'),
    });
  }
}
