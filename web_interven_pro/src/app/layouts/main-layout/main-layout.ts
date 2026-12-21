import { Component, computed, ElementRef, HostListener, inject, OnInit, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { catchError, debounceTime, distinctUntilChanged, interval, of, Subject, switchMap, tap } from 'rxjs';
import { AuthService } from '../../core/services/auth/auth.service';
import { DashboardService } from '../../core/services/dashboard/dashboard.service';
import { NotificationService } from '../../core/services/notification/notification.service';
import { RechercheService } from '../../core/services/recherche/recherche.service';
import { Entreprise } from '../../core/models/auth.model';
import { AbonnementBanner } from '../../shared/components/abonnement-banner/abonnement-banner';
import {
  RechercheGroupe,
  RechercheItem,
  RechercheResultatPlat,
} from '../../core/models/recherche.model';

@Component({
  selector: 'app-main-layout',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, AbonnementBanner],
  templateUrl: './main-layout.html',
  styleUrl: './main-layout.css',
})
export class MainLayout implements OnInit {
  authService = inject(AuthService);
  dashboardService = inject(DashboardService);
  notificationService = inject(NotificationService);
  private rechercheService = inject(RechercheService);
  private router = inject(Router);

  user = this.authService.currentUser;
  showNotifDropdown = signal(false);

  // ---------- Recherche globale ----------
  private champRecherche = viewChild<ElementRef<HTMLInputElement>>('champRecherche');
  private recherche$ = new Subject<string>();

  rechercheTexte = signal('');
  rechercheOuverte = signal(false);
  rechercheChargement = signal(false);
  rechercheErreur = signal(false);
  rechercheGroupes = signal<RechercheGroupe[]>([]);
  indexActif = signal(0);

  /** Liste à plat des résultats (sert à la navigation clavier ↑ ↓). */
  resultatsPlats = computed<RechercheResultatPlat[]>(() =>
    this.rechercheGroupes().flatMap((g) => g.items.map((i) => ({ ...i, type: g.type })))
  );

  rechercheVide = computed(
    () =>
      this.rechercheTexte().trim().length >= 2 &&
      !this.rechercheChargement() &&
      !this.rechercheErreur() &&
      this.resultatsPlats().length === 0
  );

  constructor() {
    this.recherche$
      .pipe(
        debounceTime(250),
        distinctUntilChanged(),
        tap((q) => {
          if (q.length < 2) {
            this.rechercheGroupes.set([]);
            this.rechercheChargement.set(false);
            this.rechercheErreur.set(false);
          } else {
            this.rechercheChargement.set(true);
            this.rechercheErreur.set(false);
          }
        }),
        // switchMap annule la requête précédente si l'utilisateur continue à taper
        switchMap((q) =>
          q.length < 2
            ? of(null)
            : this.rechercheService.rechercher(q).pipe(
                catchError(() => {
                  this.rechercheErreur.set(true);
                  return of(null);
                })
              )
        ),
        takeUntilDestroyed()
      )
      .subscribe((res) => {
        this.rechercheChargement.set(false);
        if (res) {
          this.rechercheGroupes.set(res.groupes);
          this.indexActif.set(0);
        }
      });


          // Rafraîchit la cloche et les compteurs toutes les 60 s, onglet visible seulement
    interval(60_000)
      .pipe(takeUntilDestroyed())
      .subscribe(() => {
        if (document.visibilityState !== 'visible') return;
        this.dashboardService.chargerInfosLayout();
        this.notificationService.chargerNotifications().subscribe({ error: () => {} });
        // Statut d'abonnement à jour (expiration, paiement confirmé, suspension par le super admin…)
        this.authService.rafraichirProfil().subscribe();
      });
  }

  ngOnInit() {
    this.dashboardService.chargerInfosLayout();
    this.notificationService.chargerNotifications().subscribe();
  }

  entrepriseNom = computed(() => {
    const detail = this.dashboardService.entrepriseDetail();
    if (detail?.nom) return detail.nom;
    const ent = this.user()?.entreprise;
    return ent && typeof ent === 'object' ? (ent as Entreprise).nom : 'Mon Entreprise';
  });

  entrepriseVille = computed(() => {
    return this.dashboardService.entrepriseDetail()?.ville || 'Lomé';
  });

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

  todayFormatted = computed(() => {
    const formatted = new Intl.DateTimeFormat('fr-FR', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }).format(new Date());
    return formatted.charAt(0).toUpperCase() + formatted.slice(1);
  });

  logout() {
    this.authService.logout();
  }

  // ---------- Recherche globale : actions ----------
  /** Ctrl+K (ou ⌘K sur Mac) place le curseur dans la barre de recherche. */
  @HostListener('document:keydown', ['$event'])
  onRaccourciClavier(event: KeyboardEvent) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      this.champRecherche()?.nativeElement.focus();
      this.champRecherche()?.nativeElement.select();
      this.rechercheOuverte.set(true);
    }
  }

  /** Clic en dehors de la barre : on ferme la liste de résultats. */
  @HostListener('document:click', ['$event'])
  onClicExterieur(event: MouseEvent) {
    const cible = event.target as HTMLElement;
    if (!cible.closest('.search-wrapper')) {
      this.rechercheOuverte.set(false);
    }
  }

  onRechercheInput(valeur: string) {
    this.rechercheTexte.set(valeur);
    this.rechercheOuverte.set(true);
    this.recherche$.next(valeur.trim());
  }

  onRechercheClavier(event: KeyboardEvent) {
    const total = this.resultatsPlats().length;
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault();
        if (total) this.indexActif.set((this.indexActif() + 1) % total);
        break;
      case 'ArrowUp':
        event.preventDefault();
        if (total) this.indexActif.set((this.indexActif() - 1 + total) % total);
        break;
      case 'Enter': {
        const choisi = this.resultatsPlats()[this.indexActif()];
        if (choisi) {
          event.preventDefault();
          this.ouvrirResultat(choisi);
        }
        break;
      }
      case 'Escape':
        this.fermerRecherche(true);
        break;
    }
  }

  ouvrirItem(groupe: RechercheGroupe, item: RechercheItem) {
    this.ouvrirResultat({ ...item, type: groupe.type });
  }

  ouvrirResultat(r: RechercheResultatPlat) {
    const terme = r.terme || r.titre;
    switch (r.type) {
      case 'intervention':
        this.router.navigate(['/interventions', r.id]);
        break;
      case 'client':
        this.router.navigate(['/clients'], { queryParams: { q: terme } });
        break;
      case 'equipement':
        this.router.navigate(['/equipements'], { queryParams: { q: terme } });
        break;
      case 'devis':
        this.router.navigate(['/devis']);
        break;
      case 'facture':
        this.router.navigate(['/factures'], { queryParams: { q: terme } });
        break;
      case 'paiement':
        this.router.navigate(['/paiements'], { queryParams: { q: terme } });
        break;
      case 'service':
        this.router.navigate(['/services']);
        break;
      case 'technicien':
        this.router.navigate(['/techniciens']);
        break;
    }
    this.fermerRecherche(true);
  }

  fermerRecherche(vider = false) {
    this.rechercheOuverte.set(false);
    if (vider) {
      this.rechercheTexte.set('');
      this.rechercheGroupes.set([]);
      this.recherche$.next('');
      this.champRecherche()?.nativeElement.blur();
    }
  }

  /** Icône affichée devant chaque résultat. */
  iconeType(type: string): string {
    const icones: Record<string, string> = {
      intervention: '🔧',
      client: '👥',
      equipement: '❄️',
      devis: '📄',
      facture: '🧾',
      paiement: '💳',
      service: '📋',
      technicien: '👷',
    };
    return icones[type] ?? '🔍';
  }

  /** Position d'un résultat dans la liste à plat (pour la surbrillance clavier). */
  indexPlat(groupe: RechercheGroupe, i: number): number {
    let offset = 0;
    for (const g of this.rechercheGroupes()) {
      if (g === groupe) break;
      offset += g.items.length;
    }
    return offset + i;
  }
}
