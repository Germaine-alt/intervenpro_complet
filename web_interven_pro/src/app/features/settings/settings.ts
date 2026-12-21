import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { EntrepriseService } from '../../core/services/entreprise/entreprise.service';
import { DashboardService } from '../../core/services/dashboard/dashboard.service';
import { ToastService } from '../../core/services/toast/toast.service';
import { AbonnementService } from '../../core/services/abonnement/abonnement.service';
import { Entreprise, PlanAbonnement, Utilisateur } from '../../core/models/auth.model';

@Component({
  selector: 'app-settings',
  imports: [ReactiveFormsModule],
  templateUrl: './settings.html',
  styleUrl: './settings.css',
})
export class Settings implements OnInit {
  private entrepriseService = inject(EntrepriseService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);
  private abonnementService = inject(AbonnementService);
  private route = inject(ActivatedRoute);

  activeTab = signal<'entreprise' | 'equipe' | 'abonnement'>('entreprise');
  entreprise = signal<Entreprise | null>(null);
  utilisateurs = signal<Utilisateur[]>([]);
  plans = signal<PlanAbonnement[]>([]);
  planEnCours = signal<number | null>(null); // plan dont le paiement est en préparation

  isLoading = signal(true);
  isSaving = signal(false);

  // Gestion du logo (aperçu local + fichier à uploader)
  selectedLogoFile = signal<File | null>(null);
  logoPreviewUrl = signal<string | null>(null);

  // Modale ajout membre d'équipe (Secrétaire ou Technicien)
  showUserModal = signal(false);
  tempPasswordInfo = signal<{ nom: string; mdp: string } | null>(null);

  villesTogo = ['Lomé', 'Kara', 'Sokodé', 'Atakpamé', 'Kpalimé', 'Dapaong', 'Tsévié', 'Aného'];

  entrepriseForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    adresse: [''],
    telephone: ['', [Validators.required]],
    ville: ['Lomé'],
    email: ['', [Validators.email]],
    numero_fiscal: [''],
    mentions_facture: [''],
    conditions_prestation: [''],
  });

  userForm = this.fb.nonNullable.group({
    role: ['secretaire' as 'secretaire' | 'technicien', [Validators.required]],
    nom: ['', [Validators.required]],
    prenom: [''],
    telephone: ['', [Validators.required]],
    identifiant: ['', [Validators.required]],
    email: [''],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });

  statutAbonnementLabel = computed(() => {
    const map: Record<string, string> = {
      essai: 'Période d’essai gratuit',
      actif: 'Abonnement actif',
      expire: 'Abonnement expiré (Lecture seule)',
      suspendu: 'Compte suspendu',
    };
    return map[this.entreprise()?.statut || ''] || 'Essai gratuit';
  });

  ngOnInit() {
    if (this.route.snapshot.queryParamMap.get('tab') === 'abonnement') {
      this.activeTab.set('abonnement');
    }
    this.chargerDonnees();
    this.abonnementService.plans().subscribe({ next: (p) => this.plans.set(p) });
  }

  chargerDonnees() {
    this.isLoading.set(true);
    this.entrepriseService.getEntreprise().subscribe({
      next: (ent) => {
        this.isLoading.set(false);
        this.entreprise.set(ent);
        this.logoPreviewUrl.set(ent.logo);
        this.entrepriseForm.patchValue({
          nom: ent.nom || '',
          adresse: ent.adresse || '',
          telephone: ent.telephone || '',
          ville: ent.ville || 'Lomé',
          email: ent.email || '',
          numero_fiscal: ent.numero_fiscal || '',
          mentions_facture: ent.mentions_facture || '',
          conditions_prestation: ent.conditions_prestation || '',
        });
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Impossible de charger les paramètres de l’entreprise.');
      },
    });

    this.chargerEquipe();
  }

  chargerEquipe() {
    this.entrepriseService.getUtilisateurs().subscribe({
      next: (res) => this.utilisateurs.set(res.results || []),
    });
  }

    onLogoSelected(event: Event) {
    const input = event.target as HTMLInputElement;
    const file = input.files?.item(0);
    if (file) {
      this.selectedLogoFile.set(file);
      const reader = new FileReader();
      reader.onload = () => this.logoPreviewUrl.set(reader.result as string);
      reader.readAsDataURL(file);
    }
  }


  enregistrerEntreprise() {
    if (this.entrepriseForm.invalid) {
      this.entrepriseForm.markAllAsTouched();
      this.toastService.warning('Vérifiez les champs obligatoires (*).');
      return;
    }

    this.isSaving.set(true);
    const val = this.entrepriseForm.getRawValue();
    const logoFile = this.selectedLogoFile();

    let payload: FormData | Partial<Entreprise>;
    if (logoFile) {
      const fd = new FormData();
      Object.entries(val).forEach(([k, v]) => fd.append(k, v || ''));
      fd.append('logo', logoFile);
      payload = fd;
    } else {
      payload = val;
    }

    this.entrepriseService.updateEntreprise(payload).subscribe({
      next: (updated) => {
        this.isSaving.set(false);
        this.selectedLogoFile.set(null);
        this.entreprise.set(updated);
        this.toastService.success('Paramètres de l’entreprise enregistrés !');
        this.dashboardService.chargerInfosLayout();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.toastService.error(
          err.error?.detail || 'Erreur lors de la sauvegarde des paramètres.'
        );
      },
    });
  }

  // --- GESTION ÉQUIPE ---

  ouvrirAjoutMembre() {
    this.userForm.reset({
      role: 'secretaire',
      nom: '',
      prenom: '',
      telephone: '',
      identifiant: '',
      email: '',
      password: '',
    });
    this.showUserModal.set(true);
  }

  creerMembre() {
    if (this.userForm.invalid) {
      this.userForm.markAllAsTouched();
      this.toastService.warning('Remplissez les champs obligatoires (mot de passe 8 car. min).');
      return;
    }

    this.isSaving.set(true);
    this.entrepriseService.createUtilisateur(this.userForm.getRawValue()).subscribe({
      next: () => {
        this.isSaving.set(false);
        this.showUserModal.set(false);
        this.toastService.success('Compte utilisateur créé avec succès.');
        this.chargerEquipe();
      },
      error: (err) => {
        this.isSaving.set(false);
        const idErr = Array.isArray(err.error?.identifiant)
          ? err.error.identifiant
          : err.error?.identifiant;
        this.toastService.error(idErr || err.error?.detail || 'Erreur lors de la création.');
      },
    });
  }

  basculerStatutUtilisateur(u: Utilisateur) {
    if (u.role === 'gerant') return;
    this.entrepriseService.updateUtilisateur(u.id, { is_active: !u.is_active }).subscribe({
      next: () => {
        this.toastService.success(u.is_active ? 'Compte désactivé.' : 'Compte activé.');
        this.chargerEquipe();
      },
    });
  }

  reinitialiserMdp(u: Utilisateur) {
    if (!confirm(`Générer un nouveau mot de passe temporaire pour ${u.prenom} ${u.nom} ?`)) return;
    this.entrepriseService.reinitialiserMotDePasseUtilisateur(u.id).subscribe({
      next: (res) => {
        this.tempPasswordInfo.set({
          nom: `${u.prenom} ${u.nom}`,
          mdp: res.mot_de_passe_temporaire,
        });
      },
    });
  }

  roleLabel(role: string): string {
    const map: Record<string, string> = {
      gerant: 'Gérant',
      secretaire: 'Secrétaire',
      technicien: 'Technicien',
    };
    return map[role] || role;
  }

  formatDate(dateIso?: string | null): string {
    if (!dateIso) return '—';
    return new Date(dateIso).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
    });
  }

  /** Lance le paiement Mobile Money (FedaPay) : redirection vers la page de paiement. */
  payer(plan: PlanAbonnement) {
    this.planEnCours.set(plan.id);
    this.abonnementService.payer(plan.id).subscribe({
      next: (res) => {
        window.location.href = res.url_paiement;
      },
      error: (err) => {
        this.planEnCours.set(null);
        this.toastService.error(err.error?.detail || 'Impossible de lancer le paiement. Réessayez.');
      },
    });
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant) + ' FCFA';
  }
}
