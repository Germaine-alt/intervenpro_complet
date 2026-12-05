import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Service } from '../../../core/models/service.model';

@Component({
  selector: 'app-service-list',
  imports: [ReactiveFormsModule],
  templateUrl: './service-list.html',
  styleUrl: './service-list.css',
})
export class ServiceList implements OnInit {
  private catalogueApi = inject(CatalogueServiceApi);
  authService = inject(AuthService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);

  services = signal<Service[]>([]);
  isLoading = signal(true);
  isSaving = signal(false);
  showModal = signal(false);
  editingId = signal<number | null>(null);

  serviceForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    description: [''],
    prix_indicatif:[0],
    actif: [true],
  });


  ngOnInit() {
    this.chargerServices();
  }

  chargerServices() {
    this.isLoading.set(true);
    this.catalogueApi.getServices().subscribe({
      next: (res) => {
        this.isLoading.set(false);
        this.services.set(res.results || []);
      },
      error: () => this.isLoading.set(false),
    });
  }

  ouvrirCreation() {
    this.editingId.set(null);
    this.serviceForm.reset({ nom: '', description: '', prix_indicatif: 0, actif: true });
    this.showModal.set(true);
  }

  ouvrirEdition(s: Service) {
    this.editingId.set(s.id);
    this.serviceForm.reset({
      nom: s.nom,
      description: s.description || '',
      prix_indicatif: s.prix_indicatif || 0,
      actif: s.actif,
    });
    this.showModal.set(true);
  }

  sauvegarder() {
    if (this.serviceForm.invalid) {
      this.serviceForm.markAllAsTouched();
      return;
    }
    this.isSaving.set(true);
    const val = this.serviceForm.getRawValue();
    const payload = {
      ...val,
      prix_indicatif: val.prix_indicatif > 0 ? val.prix_indicatif : null,
    };

    const id = this.editingId();
    const req$ = id
      ? this.catalogueApi.updateService(id, payload)
      : this.catalogueApi.createService(payload);

    req$.subscribe({
      next: () => {
        this.isSaving.set(false);
        this.showModal.set(false);
        this.toastService.success(id ? 'Service mis à jour.' : 'Nouveau service ajouté.');
        this.chargerServices();
      },
      error: () => {
        this.isSaving.set(false);
        this.toastService.error('Erreur lors de l’enregistrement.');
      },
    });
  }

  supprimer(s: Service) {
    if (!confirm(`Supprimer le service « ${s.nom} » ? Les anciens documents conservent leur libellé.`)) return;
    this.catalogueApi.deleteService(s.id).subscribe({
      next: () => {
        this.toastService.success('Service supprimé.');
        this.chargerServices();
      },
      error: (err) => this.toastService.error(err.error?.detail || 'Suppression impossible.'),
    });
  }

  formatFcfa(montant: number | null): string {
    if (!montant) return 'Sur devis';
    return new Intl.NumberFormat('fr-FR').format(montant) + ' F';
  }
}
