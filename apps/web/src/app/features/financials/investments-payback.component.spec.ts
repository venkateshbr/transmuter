import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject } from 'rxjs';
import { describe, expect, it, vi } from 'vitest';
import { ApiService } from '../../core/services/api.service';
import { TenantReportingContextService } from '../../core/services/tenant-reporting-context.service';
import { InvestmentsPaybackComponent } from './investments-payback.component';

const emptyResponse = {
  value_year: 2028,
  scenario: 'plan_base',
  summary: {
    benefits_total: '0.0000',
    recurring_costs: '0.0000',
    one_off_investment: '0.0000',
    net_run_rate_value: '0.0000',
    payback_label: 'N/A',
    initiatives_with_payback: 0,
    initiatives_not_reached: 0,
  },
  rows: [],
};

describe('InvestmentsPaybackComponent', () => {
  it('distinguishes loading, request failure, and a successful empty portfolio', async () => {
    const request = new Subject<typeof emptyResponse>();
    const get = vi.fn(() => request.asObservable());
    await TestBed.configureTestingModule({
      imports: [InvestmentsPaybackComponent],
      providers: [
        provideRouter([]),
        { provide: ApiService, useValue: { get } },
        {
          provide: TenantReportingContextService,
          useValue: {
            ensureLoaded: vi.fn(),
            currency: vi.fn(() => 'USD'),
            formatMoney: (value: string | number | null | undefined) => `$${Number(value || 0)}`,
          },
        },
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(InvestmentsPaybackComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[data-testid="payback-loading"]')).not.toBeNull();

    request.error({ error: { detail: 'Sentinel API failure' } });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[data-testid="payback-error"]')?.textContent)
      .toContain('Sentinel API failure');
    expect(fixture.nativeElement.textContent).not.toContain('No investment or run-rate value data is available.');

    const retry = new Subject<typeof emptyResponse>();
    get.mockReturnValueOnce(retry.asObservable());
    fixture.componentInstance.load();
    retry.next(emptyResponse);
    retry.complete();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[data-testid="payback-context"]')?.textContent)
      .toContain('Governed financial metric values');
    expect(fixture.nativeElement.textContent).toContain('2028 / USD');
    expect(fixture.nativeElement.textContent).toContain('No investment or run-rate value data is available.');
  });
});
