import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Metiers } from './metiers';

describe('Metiers', () => {
  let component: Metiers;
  let fixture: ComponentFixture<Metiers>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [Metiers],
    }).compileComponents();

    fixture = TestBed.createComponent(Metiers);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
