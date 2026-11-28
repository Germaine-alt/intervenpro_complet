import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';

@Component({
  selector: 'app-inscription',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './inscription.html',
  styleUrl: './inscription.css',
})
export class Inscription {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastService = inject(ToastService);
  private router = inject(Router);

  isLoading = signal(false);

  secteurs = [
    { value: 'climatisation_froid', label: 'Climatisation & Froid' },
    { value: 'plomberie', label: 'Plomberie' },
    { value: 'electricite', label: 'Électricité' },
    { value: 'informatique_reseau', label: 'Informatique & Réseau' },
    { value: 'maintenance_generale', label: 'Maintenance générale' },
    { value: 'autre', label: 'Autre' },
  ];

  inscriptionForm = this.fb.nonNullable.group({
    nom_entreprise: ['', [Validators.required]],
    secteur: ['climatisation_froid', [Validators.required]],
    telephone: ['', [Validators.required]],
    email: ['', [Validators.email]],
    ville: ['Lomé'],
    gerant_nom: ['', [Validators.required]],
    gerant_prenom: [''],
    identifiant: ['', [Validators.required]],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });

  onSubmit() {
    if (this.inscriptionForm.invalid) {
      this.inscriptionForm.markAllAsTouched();
      this.toastService.warning(
        'Vérifiez les champs obligatoires (*) et le format de l’e-mail ou du mot de passe (8 car. min).',
        'Formulaire incomplet'
      );
      return;
    }

    this.isLoading.set(true);

    this.authService.registerEntreprise(this.inscriptionForm.getRawValue()).subscribe({
      next: () => {
        this.isLoading.set(false);
        this.authService.clearSession();
        this.router.navigate(['/login'], { queryParams: { registered: 'true' } });
      },
      error: (err) => {
        this.isLoading.set(false);

        if (err.status === 400 && err.error) {
          // Parcourt toutes les erreurs renvoyées par DRF et affiche la plus claire
          const labels: Record<string, string> = {
            nom_entreprise: 'Nom entreprise',
            telephone: 'Téléphone',
            email: 'E-mail',
            identifiant: 'Identifiant',
            password: 'Mot de passe',
            non_field_errors: 'Erreur',
          };

          const firstKey = Object.keys(err.error)[0];
          const rawMsg = err.error[firstKey];
          const cleanMsg = Array.isArray(rawMsg) ? rawMsg[0] : rawMsg;
          const label = labels[firstKey] || firstKey;

          this.toastService.error(`${label} : ${cleanMsg}`, 'Validation refusée');
        } else if (err.status === 0) {
          this.toastService.error('Impossible de joindre le serveur.', 'Serveur inaccessible');
        } else {
          this.toastService.error('Erreur lors de la création du compte entreprise.');
        }
      },
    });
  }
}
