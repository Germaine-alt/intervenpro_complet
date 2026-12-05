import { Component, OnInit, OnDestroy, AfterViewInit, ViewEncapsulation } from '@angular/core';
import { RouterOutlet, RouterLink, RouterLinkActive } from '@angular/router';

@Component({
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  selector: 'app-public-layout',
  styleUrl: './public-layout.css',
  templateUrl: './public-layout.html',
  encapsulation: ViewEncapsulation.None
})
export class PublicLayout implements OnInit, AfterViewInit, OnDestroy {

  private stylesVitrine = [
    '/vitrine/lib/animate/animate.min.css',
    '/vitrine/lib/owlcarousel/assets/owl.carousel.min.css',
    '/vitrine/lib/tempusdominus/css/tempusdominus-bootstrap-4.min.css',
    '/vitrine/css/bootstrap.min.css',
    '/vitrine/css/style.css'
  ];

  // L'ordre est important : chaque script dépend des précédents
  private scriptsVitrine = [
    'https://code.jquery.com/jquery-3.4.1.min.js',
    'https://cdn.jsdelivr.net/npm/bootstrap@5.0.0/dist/js/bootstrap.bundle.min.js',
    '/vitrine/lib/wow/wow.min.js',
    '/vitrine/lib/easing/easing.min.js',
    '/vitrine/lib/waypoints/waypoints.min.js',
    '/vitrine/lib/counterup/counterup.min.js',
    '/vitrine/lib/owlcarousel/owl.carousel.min.js',
    '/vitrine/lib/tempusdominus/js/moment.min.js',
    '/vitrine/lib/tempusdominus/js/moment-timezone.min.js',
    '/vitrine/lib/tempusdominus/js/tempusdominus-bootstrap-4.min.js',

    '/vitrine/js/main.js'
  ];

  ngOnInit(): void {
    this.stylesVitrine.forEach(href => {
      if (!document.querySelector(`link[href="${href}"]`)) {
        const link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = href;
        link.setAttribute('data-vitrine-style', 'true');
        document.head.appendChild(link);
      }
    });
  }

  async ngAfterViewInit(): Promise<void> {
    // Chargement un par un, dans l'ordre
    for (const url of this.scriptsVitrine) {
      try {
        await this.chargerScript(url);
      } catch (e) {
        console.error('Script vitrine non chargé :', url);
      }
    }
  }

  ngOnDestroy(): void {
    document.querySelectorAll('link[data-vitrine-style="true"]').forEach(el => el.remove());
  }

  private chargerScript(url: string): Promise<void> {
    return new Promise((resolve, reject) => {

      if (document.querySelector(`script[src="${url}"]`)) {
        resolve();
        return;
      }
      const script = document.createElement('script');
      script.src = url;
      script.onload = () => resolve();
      script.onerror = () => reject();
      document.body.appendChild(script);
    });
  }
}