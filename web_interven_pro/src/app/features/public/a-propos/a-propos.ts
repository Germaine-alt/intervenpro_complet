import { Component, ViewEncapsulation } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  imports: [RouterLink],
  selector: 'app-a-propos',
  styleUrl: './a-propos.css',
  templateUrl: './a-propos.html',
  encapsulation: ViewEncapsulation.None,
})
export class APropos {}