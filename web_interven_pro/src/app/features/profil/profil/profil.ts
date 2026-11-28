import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';

@Component({
  selector: 'app-profil',
  imports: [ReactiveFormsModule],
  templateUrl: './profil.html',
  styleUrl: './profil.css',
})
export class Profil implements OnInit {
  authService = inject(AuthService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);

  user = this.authService.currentUser;
  isSavingInfos = signal(false);
  isSavingPwd = signal(false);

  initials = computed(() => {
    const u = this.user();
    if (!u) return 'IP';
    const p = u.prenom?.charAt(0) || '';
    const n = u.nom?.charAt(0) || '';
    return (p + n).toUpperCase() || u.identifiant.slice(0, 2).toUpperCase();
  });

  roleLabel = computed(() => {
    const roles: Record<string, string> = {
      gerant: 'Gérant',
      secretaire: 'Secrétaire',
      super_admin: 'Super Admin',
      technicien: 'Technicien',
    };
    return roles[this.user()?.role || ''] || '';
  });

  infosForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    prenom: [''],
    telephone: ['', [Validators.required]],
    email: ['', [Validators.email]],
  });

  pwdForm = this.fb.nonNullable.group({
    ancien_password: ['', [Validators.required]],
    nouveau_password: ['', [Validators.required, Validators.minLength(8)]],
    confirm_password: ['', [Validators.required]],
  });

  ngOnInit() {
    const u = this.user();
    if (u) {
      this.infosForm.patchValue({
        nom: u.nom || '',
        prenom: u.prenom || '',
        telephone: u.telephone || '',
        email: u.email || '',
      });
    }
  }

  sauvegarderInfos() {
    if (this.infosForm.invalid) {
      this.infosForm.markAllAsTouched();
      this.toastService.warning('Vérifiez les champs obligatoires (*) et le format de l’e-mail.');
      return;
    }

    this.isSavingInfos.set(true);
    this.authService.updateMe(this.infosForm.getRawValue()).subscribe({
      next: () => {
        this.isSavingInfos.set(false);
        this.toastService.success('Vos informations personnelles ont été mises à jour.');
      },
      error: (err) => {
        this.isSavingInfos.set(false);
        this.toastService.error(
          err.error?.detail || 'Impossible de mettre à jour vos informations.'
        );
      },
    });
  }

  modifierMotDePasse() {
    if (this.pwdForm.invalid) {
      this.pwdForm.markAllAsTouched();
      this.toastService.warning(
        'Remplissez tous les champs (8 caractères minimum pour le nouveau mot de passe).'
      );
      return;
    }

    const { ancien_password, nouveau_password, confirm_password } = this.pwdForm.getRawValue();
    if (nouveau_password !== confirm_password) {
      this.toastService.error('Les deux nouveaux mots de passe ne correspondent pas.');
      return;
    }

    this.isSavingPwd.set(true);
    this.authService.changerMotDePasse({ ancien_password, nouveau_password }).subscribe({
      next: () => {
        this.isSavingPwd.set(false);
        this.pwdForm.reset();
        this.toastService.success('Votre mot de passe a été modifié avec succès !');
      },
      error: (err) => {
        this.isSavingPwd.set(false);
        const msg =
          err.error?.ancien_password?.[0] ||
          err.error?.nouveau_password?.[0] ||
          err.error?.detail ||
          'Mot de passe actuel incorrect.';
        this.toastService.error(msg);
      },
    });
  }

  formatDate(dateIso?: string | null): string {
    if (!dateIso) return '—';
    return new Date(dateIso).toLocaleDateString('fr-FR');
  }
}
