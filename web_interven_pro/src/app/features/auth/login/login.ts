import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink, ActivatedRoute } from '@angular/router';
import { AuthService } from '../../../core/services/auth/auth.service';
import { ToastService } from '../../../core/services/toast/toast.service';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login implements OnInit {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastService = inject(ToastService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);

  isLoading = signal(false);

  loginForm = this.fb.nonNullable.group({
    identifiant: ['', [Validators.required]],
    password: ['', [Validators.required]],
  });

  ngOnInit() {
    // Affiche un toast vert si l'utilisateur vient de créer son compte
    if (this.route.snapshot.queryParams['registered'] === 'true') {
      this.toastService.success(
        'Votre compte entreprise est prêt. Connectez-vous pour démarrer.',
        'Inscription réussie'
      );
    }
  }

  onSubmit() {
    if (this.loginForm.invalid) {
      this.loginForm.markAllAsTouched();
      this.toastService.warning('Veuillez saisir votre identifiant et votre mot de passe.');
      return;
    }

    this.isLoading.set(true);

    this.authService.login(this.loginForm.getRawValue()).subscribe({
       next: () => {
        this.isLoading.set(false);
        const user = this.authService.currentUser();

        // 1. Le technicien n'utilise pas le back-office web
        if (user?.role === 'technicien') {
          this.authService.clearSession();
          this.toastService.warning(
            'L’espace web est réservé au bureau. Veuillez utiliser l’application mobile IntervenPro.',
            'Accès technicien'
          );
          return;
        }

        this.toastService.success(
          `Ravi de vous revoir, ${user?.prenom || user?.nom || ''} !`,
          'Connexion réussie'
        );

        // 2. Redirection selon le rôle (Super Admin vs Gérant/Secrétaire)
        if (user?.role === 'super_admin') {
          this.router.navigate(['/super-admin']);
        } else {
          const returnUrl = this.route.snapshot.queryParams['returnUrl'] || '/dashboard';
          this.router.navigateByUrl(returnUrl);
        }
      },

      error: (err) => {
        this.isLoading.set(false);

        if (err.status === 401 || err.status === 400) {
          this.toastService.error('Identifiant ou mot de passe incorrect.', 'Échec de connexion');
        } else if (err.status === 429) {
          this.toastService.warning(
            'Trop de tentatives. Patientez une minute avant de réessayer.',
            'Compte temporairement bloqué'
          );
        } else if (err.status === 0) {
          this.toastService.error(
            'Impossible de joindre le serveur Django. Vérifiez qu’il est démarré.',
            'Serveur inaccessible'
          );
        } else {
          this.toastService.error('Une erreur inattendue est survenue.');
        }
      },
    });
  }
}
