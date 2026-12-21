import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AbonnementRetour } from './abonnement-retour';

describe('AbonnementRetour', () => {
  let component: AbonnementRetour;
  let fixture: ComponentFixture<AbonnementRetour>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AbonnementRetour],
    }).compileComponents();

    fixture = TestBed.createComponent(AbonnementRetour);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
