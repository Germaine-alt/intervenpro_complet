import { Component, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  imports: [RouterLink],
  selector: 'app-metiers',
  styleUrl: './metiers.css',
  templateUrl: './metiers.html',
})
export class Metiers {
  readonly onglet = signal(0);

  choisir(index: number, event: Event): void {
    event.preventDefault();
    this.onglet.set(index);
  }
}
