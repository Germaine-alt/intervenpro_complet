import { Injectable, inject, signal, computed } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { switchMap, tap, catchError, of, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import {
  Entreprise,
  InscriptionEntrepriseRequest,
  InscriptionResponse,
  LoginRequest,
  LoginResponse,
  Utilisateur,
} from '../../models/auth.model';

@Injectable({
  providedIn: 'root',
})
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  private apiUrl = environment.apiUrl;

  private readonly ACCESS_KEY = 'intervenpro_access';
  private readonly REFRESH_KEY = 'intervenpro_refresh';
  private readonly USER_KEY = 'intervenpro_user';

  // État réactif de l'utilisateur connecté
  currentUser = signal<Utilisateur | null>(this.getUserFromStorage());

  // Helpers pratiques pour les menus, guards et écrans
  isAuthenticated = computed(() => !!this.currentUser() && !!this.getAccessToken());
  isGerant = computed(() => this.currentUser()?.role === 'gerant');
  isSecretaire = computed(() => this.currentUser()?.role === 'secretaire');
  isTechnicien = computed(() => this.currentUser()?.role === 'technicien');
  isSuperAdmin = computed(() => this.currentUser()?.role === 'super_admin');

  // Détecte si l'entreprise est en lecture seule (abonnement expiré ou suspendu)
  isReadOnly = computed(() => {
    const ent = this.currentUser()?.entreprise;
    if (ent && typeof ent === 'object') {
      return Boolean((ent as Entreprise).lecture_seule);
    }
    return false;
  });

  /**
   * 1. Envoie identifiant + password à SimpleJWT (/auth/login/)
   * 2. Sauvegarde access + refresh
   * 3. Appelle automatiquement /auth/me/ pour charger le profil et l'entreprise
   */
  login(credentials: LoginRequest) {
  return this.http.post<LoginResponse>(`${this.apiUrl}/auth/login/`, credentials).pipe(
    tap((tokens) => this.saveTokens(tokens)),
    // /auth/me/ est réservé aux utilisateurs d'une entreprise : le super admin reçoit 403
    // et se charge via /super-admin/me/
    switchMap(() =>
      this.getMe().pipe(
        catchError((err) => (err.status === 403 ? this.getMeSuperAdmin() : throwError(() => err)))
      )
    )
  );
}

  /** Inscription d'une nouvelle entreprise + création du compte gérant */
    /** Inscription d'une nouvelle entreprise + création du compte gérant + connexion auto */
  registerEntreprise(payload: InscriptionEntrepriseRequest) {
    return this.http
      .post<InscriptionResponse>(`${this.apiUrl}/auth/inscription/`, payload)
      .pipe(
        tap((res) => {
          if (res?.tokens?.access) {
            this.saveTokens(res.tokens);
            const userComplete: Utilisateur = {
              ...res.utilisateur,
              entreprise: res.entreprise as Entreprise,
            };
            localStorage.setItem(this.USER_KEY, JSON.stringify(userComplete));
            this.currentUser.set(userComplete);
          }
        })
      );
  }
/** Profil du super admin (/super-admin/me/) */
getMeSuperAdmin() {
  return this.http.get<Utilisateur>(`${this.apiUrl}/super-admin/me/`).pipe(
    tap((user) => {
      localStorage.setItem(this.USER_KEY, JSON.stringify(user));
      this.currentUser.set(user);
    })
  );
}

  /** Récupère ou rafraîchit le profil de l'utilisateur connecté (/auth/me/) */
  getMe() {
    return this.http.get<Utilisateur>(`${this.apiUrl}/auth/me/`).pipe(
      tap((user) => {
        localStorage.setItem(this.USER_KEY, JSON.stringify(user));
        this.currentUser.set(user);
      })
    );
  }

  /** Rafraîchit le token d'accès via /auth/refresh/ */
  refreshToken() {
    const refresh = this.getRefreshToken();
    return this.http
      .post<{ access: string; refresh?: string }>(`${this.apiUrl}/auth/refresh/`, { refresh })
      .pipe(
        tap((res) => {
          localStorage.setItem(this.ACCESS_KEY, res.access);
          if (res.refresh) {
            localStorage.setItem(this.REFRESH_KEY, res.refresh);
          }
        })
      );
  }

  /** Mot de passe oublié : envoi du code à 6 chiffres */
  motDePasseOublie(identifiant: string) {
    return this.http.post<{ detail: string }>(`${this.apiUrl}/auth/mot-de-passe/oublie/`, {
      identifiant,
    });
  }

  /** Réinitialisation avec le code à 6 chiffres */
  reinitialiserMotDePasse(payload: {
    identifiant: string;
    code: string;
    nouveau_password: string;
  }) {
    return this.http.post<{ detail: string }>(
      `${this.apiUrl}/auth/mot-de-passe/reinitialiser/`,
      payload
    );
  }

  /** Déconnexion (blacklist le refresh token côté Django + nettoie le navigateur) */
  logout() {
    const refresh = this.getRefreshToken();
    const request$ = refresh
      ? this.http.post(`${this.apiUrl}/auth/logout/`, { refresh }).pipe(catchError(() => of(null)))
      : of(null);

    request$.subscribe(() => {
      this.clearSession();
      this.router.navigate(['/login']);
    });
  }

  clearSession() {
    localStorage.removeItem(this.ACCESS_KEY);
    localStorage.removeItem(this.REFRESH_KEY);
    localStorage.removeItem(this.USER_KEY);
    this.currentUser.set(null);
  }

  getAccessToken(): string | null {
    return localStorage.getItem(this.ACCESS_KEY);
  }

  getRefreshToken(): string | null {
    return localStorage.getItem(this.REFRESH_KEY);
  }

  private saveTokens(tokens: LoginResponse) {
    localStorage.setItem(this.ACCESS_KEY, tokens.access);
    if (tokens.refresh) {
      localStorage.setItem(this.REFRESH_KEY, tokens.refresh);
    }
  }

  private getUserFromStorage(): Utilisateur | null {
    const raw = localStorage.getItem(this.USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as Utilisateur;
    } catch {
      return null;
    }
  }


    /** Met à jour les informations personnelles de l'utilisateur connecté */
  updateMe(payload: { nom?: string; prenom?: string; telephone?: string; email?: string }) {
    return this.http.patch<Utilisateur>(`${this.apiUrl}/auth/me/`, payload).pipe(
      tap((updatedUser) => {
        localStorage.setItem(this.USER_KEY, JSON.stringify(updatedUser));
        this.currentUser.set(updatedUser);
      })
    );
  }

  /** Changement de mot de passe depuis l'espace connecté */
  changerMotDePasse(payload: { ancien_password: string; nouveau_password: string }) {
    return this.http.post<{ detail: string }>(
      `${this.apiUrl}/auth/mot-de-passe/changer/`,
      payload
    );
  }

}

