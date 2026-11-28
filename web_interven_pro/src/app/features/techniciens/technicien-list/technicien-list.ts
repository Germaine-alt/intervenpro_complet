import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { EntrepriseService } from '../../../core/services/entreprise/entreprise.service';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Utilisateur } from '../../../core/models/auth.model';

@Component({
  selector: 'app-technicien-list',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './technicien-list.html',
  styleUrl: './technicien-list.css',
})
export class TechnicienList implements OnInit {
  private entrepriseService = inject(EntrepriseService);
  authService = inject(AuthService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);

  techniciens = signal<Utilisateur[]>([]);
  isLoading = signal(true);
  isSaving = signal(false);
  showModal = signal(false);
  tempPasswordInfo = signal<{ nom: string; mdp: string } | null>(null);

  techForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    prenom: [''],
    identifiant: ['', [Validators.required]],
    telephone: ['', [Validators.required]],
    email: [''],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });

  ngOnInit() {
    this.chargerTechniciens();
  }

  chargerTechniciens() {
    this.isLoading.set(true);
    this.entrepriseService.getUtilisateurs('technicien').subscribe({
      next: (res) => {
        this.isLoading.set(false);
        this.techniciens.set(res.results || []);
      },
      error: () => {
        this.isLoading.set(false);
      },
    });
  }

  creerTechnicien() {
    if (this.techForm.invalid) {
      this.techForm.markAllAsTouched();
      this.toastService.warning('Remplissez les champs obligatoires (mot de passe 8 car. min).');
      return;
    }

    this.isSaving.set(true);
    const val = this.techForm.getRawValue();
    this.entrepriseService
      .createUtilisateur({
        ...val,
        role: 'technicien',
      })
      .subscribe({
        next: () => {
          this.isSaving.set(false);
          this.showModal.set(false);
          this.techForm.reset();
          this.toastService.success('Technicien créé avec succès.');
          this.chargerTechniciens();
        },
        error: (err) => {
          this.isSaving.set(false);
          const idErr = Array.isArray(err.error?.identifiant)
            ? err.error.identifiant
            : err.error?.identifiant;
          const msg = idErr || err.error?.detail || 'Erreur lors de la création.';
          this.toastService.error(msg);

          this.toastService.error(msg);
        },
      });
  }

  basculerStatut(tech: Utilisateur) {
    this.entrepriseService.updateUtilisateur(tech.id, { is_active: !tech.is_active }).subscribe({
      next: () => {
        this.toastService.success(tech.is_active ? 'Compte désactivé.' : 'Compte réactivé.');
        this.chargerTechniciens();
      },
    });
  }

  depannerMotDePasse(tech: Utilisateur) {
    if (!confirm(`Générer un mot de passe temporaire pour ${tech.prenom} ${tech.nom} ?`)) return;
    this.entrepriseService.reinitialiserMotDePasseUtilisateur(tech.id).subscribe({
      next: (res) => {
        this.tempPasswordInfo.set({
          nom: `${tech.prenom} ${tech.nom}`,
          mdp: res.mot_de_passe_temporaire,
        });
      },
    });
  }

  getInitials(u: Utilisateur): string {
    return ((u.prenom?.charAt(0) || '') + (u.nom?.charAt(0) || '')).toUpperCase() || 'T';
  }
}
