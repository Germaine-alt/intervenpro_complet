import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { SuperAdminService } from '../../../core/services/super-admin/super-admin.service';
import { SuperAdminDashboard } from '../../../core/models/super-admin.model';

const MOIS = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc'];

@Component({
  selector: 'app-super-admin-dashboard',
  imports: [DatePipe],
  templateUrl: './super-admin-dashboard.html',
  styleUrl: '../super-admin-shared.css',
})
export class SuperAdminDashboardPage implements OnInit {
  private api = inject(SuperAdminService);

  data = signal<SuperAdminDashboard | null>(null);
  chargement = signal(true);
  erreur = signal(false);

  // Dimensions du graphique SVG
  readonly W = 420;
  readonly H = 190;
  private readonly M = { g: 34, d: 14, h: 14, b: 26 };

  /** Points (x, y) de la courbe d'évolution, calculés pour le SVG. */
  courbe = computed(() => {
    const pts = this.data()?.evolution_inscriptions ?? [];
    if (!pts.length) return { points: [], ligne: '', ticks: [] as { y: number; v: number }[] };
    const max = Math.max(1, ...pts.map((p) => p.total));
    const haut = Math.ceil(max / 50) * 50 || 10; // axe arrondi : 50, 100, 150…
    const { g, d, h, b } = this.M;
    const largeur = this.W - g - d;
    const hauteur = this.H - h - b;
    const points = pts.map((p, i) => ({
      x: g + (pts.length === 1 ? largeur / 2 : (i * largeur) / (pts.length - 1)),
      y: h + hauteur - (p.total / haut) * hauteur,
      label: MOIS[Number(p.mois.slice(5, 7)) - 1],
      total: p.total,
    }));
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((r) => ({ y: h + hauteur - r * hauteur, v: Math.round(r * haut) }));
    return { points, ligne: points.map((p) => `${p.x},${p.y}`).join(' '), ticks };
  });

  /** Dégradé conique du donut (actives / essai / suspendues). */
  donut = computed(() => {
    const r = this.data()?.repartition;
    if (!r) return 'conic-gradient(#e2e8f0 0 100%)';
    const total = r.actives + r.essai + r.suspendues_ou_expirees || 1;
    const a = (r.actives / total) * 100;
    const e = a + (r.essai / total) * 100;
    return `conic-gradient(#10b981 0 ${a}%, #3b82f6 ${a}% ${e}%, #f59e0b ${e}% 100%)`;
  });

  ngOnInit() {
    this.api.tableauDeBord().subscribe({
      next: (d) => {
        this.data.set(d);
        this.chargement.set(false);
      },
      error: () => {
        this.erreur.set(true);
        this.chargement.set(false);
      },
    });
  }

  statutLabel(s: string) {
    return ({ actif: 'Actif', essai: 'Essai', suspendu: 'Suspendu', expire: 'Expiré' } as Record<string, string>)[s] ?? s;
  }
}