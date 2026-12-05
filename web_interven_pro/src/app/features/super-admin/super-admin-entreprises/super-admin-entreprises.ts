import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { SuperAdminService } from '../../../core/services/super-admin/super-admin.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { ActionEntreprise, EntrepriseAdmin } from '../../../core/models/super-admin.model';

@Component({
  selector: 'app-super-admin-entreprises',
  imports: [DatePipe],
  templateUrl: './super-admin-entreprises.html',
  styleUrl: '../super-admin-shared.css',
})
export class SuperAdminEntreprisesPage implements OnInit {
  private api = inject(SuperAdminService);
  private toast = inject(ToastService);
  private route = inject(ActivatedRoute);

  entreprises = signal<EntrepriseAdmin[]>([]);
  total = signal(0);
  page = signal(1);
  q = signal('');
  statut = signal('');
  chargement = signal(true);
  enCours = signal<number | null>(null); // id de l'entreprise dont une action est en cours

  readonly TAILLE_PAGE = 25;

  ngOnInit() {
    // La barre de recherche du haut envoie ?q=…
    this.route.queryParamMap.subscribe((p) => {
      this.q.set(p.get('q') ?? '');
      this.page.set(1);
      this.charger();
    });
  }

  charger() {
    this.chargement.set(true);
    this.api.entreprises({ q: this.q(), statut: this.statut(), page: this.page() }).subscribe({
      next: (res) => {
        this.entreprises.set(res.results);
        this.total.set(res.count);
        this.chargement.set(false);
      },
      error: () => {
        this.chargement.set(false);
        this.toast.error('Impossible de charger les entreprises.');
      },
    });
  }

  onRecherche(v: string) {
    this.q.set(v.trim());
    this.page.set(1);
    this.charger();
  }

  onStatut(v: string) {
    this.statut.set(v);
    this.page.set(1);
    this.charger();
  }

  changerPage(delta: number) {
    this.page.update((p) => p + delta);
    this.charger();
  }

  get pagesTotal() {
    return Math.max(1, Math.ceil(this.total() / this.TAILLE_PAGE));
  }

  agir(e: EntrepriseAdmin, action: ActionEntreprise) {
    const messages: Record<ActionEntreprise, string> = {
      suspendre: `Suspendre « ${e.nom} » ? Son compte passera en lecture seule.`,
      activer: `Activer « ${e.nom} » pour 30 jours ?`,
      prolonger: `Prolonger l’abonnement de « ${e.nom} » de 30 jours ?`,
    };
    if (!confirm(messages[action])) return;

    this.enCours.set(e.id);
    this.api.actionEntreprise(e.id, action).subscribe({
      next: () => {
        this.enCours.set(null);
        this.toast.success(`${e.nom} : action effectuée.`);
        this.charger();
      },
      error: () => {
        this.enCours.set(null);
        this.toast.error('L’action a échoué. Réessayez.');
      },
    });
  }

  statutLabel(s: string) {
    return ({ actif: 'Actif', essai: 'Essai', suspendu: 'Suspendu', expire: 'Expiré' } as Record<string, string>)[s] ?? s;
  }
}