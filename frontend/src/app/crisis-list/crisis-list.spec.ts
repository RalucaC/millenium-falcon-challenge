import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CrisisListComponent } from './crisis-list';

describe('CrisisListComponent', () => {
  let component: CrisisListComponent;
  let fixture: ComponentFixture<CrisisListComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CrisisListComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(CrisisListComponent);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
