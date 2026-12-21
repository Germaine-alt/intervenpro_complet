import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AbonnementBanner } from './abonnement-banner';

describe('AbonnementBanner', () => {
  let component: AbonnementBanner;
  let fixture: ComponentFixture<AbonnementBanner>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AbonnementBanner],
    }).compileComponents();

    fixture = TestBed.createComponent(AbonnementBanner);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
