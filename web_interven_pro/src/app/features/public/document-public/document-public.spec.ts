import { ComponentFixture, TestBed } from '@angular/core/testing';
import { DocumentPublic } from './document-public';

describe('DocumentPublic', () => {
  let component: DocumentPublic;
  let fixture: ComponentFixture<DocumentPublic>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DocumentPublic],
    }).compileComponents();

    fixture = TestBed.createComponent(DocumentPublic);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
