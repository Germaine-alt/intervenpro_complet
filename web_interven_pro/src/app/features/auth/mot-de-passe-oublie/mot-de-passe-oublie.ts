import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';

@Component({
  selector: 'app-mot-de-passe-oublie',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './mot-de-passe-oublie.html',
  styleUrl: './mot-de-passe-oublie.css',
})
export class MotDePasseOublie {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastService = inject(ToastService);
  private router = inject(Router);

  // Étape 1 : demander le code | Étape 2 : saisir le code + nouveau mot de passe
  step = signal<1 | 2>(1);
  isLoading = signal(false);

  demandeForm = this.fb.nonNullable.group({
    identifiant: ['', [Validators.required]],
  });

  resetForm = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.minLength(6), Validators.maxLength(6)]],
    nouveau_password: ['', [Validators.required, Validators.minLength(8)]],
    confirm_password: ['', [Validators.required]],
  });

  /** Étape 1 : Envoi du code à 6 chiffres */
  onDemanderCode() {
    if (this.demandeForm.invalid) {
      this.demandeForm.markAllAsTouched();
      this.toastService.warning('Veuillez renseigner votre téléphone ou votre adresse e-mail.');
      return;
    }

    this.isLoading.set(true);
    const identifiant = this.demandeForm.getRawValue().identifiant;

    this.authService.motDePasseOublie(identifiant).subscribe({
      next: (res) => {
        this.isLoading.set(false);
        this.toastService.success(
          res?.detail || 'Si ce compte existe, un code à 6 chiffres a été envoyé.',
          'Code envoyé'
        );
        this.step.set(2);
      },
      error: (err) => {
        this.isLoading.set(false);
        if (err.status === 429) {
          this.toastService.warning('Trop de demandes. Patientez quelques minutes.');
        } else if (err.status === 0) {
          this.toastService.error('Impossible de joindre le serveur.');
        } else {
          this.toastService.error('Erreur lors de la demande de réinitialisation.');
        }
      },
    });
  }

  /** Étape 2 : Validation du code et du nouveau mot de passe */
  onReinitialiser() {
    if (this.resetForm.invalid) {
      this.resetForm.markAllAsTouched();
      this.toastService.warning('Vérifiez le code à 6 chiffres et le mot de passe (8 car. min).');
      return;
    }

    const { code, nouveau_password, confirm_password } = this.resetForm.getRawValue();

    if (nouveau_password !== confirm_password) {
      this.toastService.error('Les deux mots de passe ne correspondent pas.');
      return;
    }

    this.isLoading.set(true);
    const identifiant = this.demandeForm.getRawValue().identifiant;

    this.authService
      .reinitialiserMotDePasse({ identifiant, code, nouveau_password })
      .subscribe({
        next: (res) => {
          this.isLoading.set(false);
          this.toastService.success(
            res?.detail || 'Mot de passe modifié avec succès !',
            'Réinitialisation réussie'
          );
          this.router.navigate(['/login']);
        },
        error: (err) => {
          this.isLoading.set(false);
          const msg =
            err.error?.detail ||
            err.error?.code?.[0] ||
            err.error?.nouveau_password?.[0] ||
            'Code invalide ou expiré.';
          this.toastService.error(msg, 'Échec');
        },
      });
  }
}
