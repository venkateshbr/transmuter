import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { TenantReportingContextService } from '../../core/services/tenant-reporting-context.service';

interface PaybackSummary {
  benefits_total: string;
  recurring_costs: string;
  one_off_investment: string;
  net_run_rate_value: string;
  payback_months?: string | null;
  payback_label: string;
  initiatives_with_payback: number;
  initiatives_not_reached: number;
}

interface PaybackRow {
  initiative_id: string;
  initiative_code?: string | null;
  initiative_name: string;
  stage?: string | null;
  workstream_name?: string | null;
  benefits_total: string;
  recurring_costs: string;
  one_off_investment: string;
  net_run_rate_value: string;
  payback_months?: string | null;
  payback_label: string;
  payback_status: 'immediate' | 'payback' | 'not_reached' | 'no_investment';
}

interface PaybackResponse {
  value_year?: number | null;
  scenario: string;
  summary: PaybackSummary;
  rows: PaybackRow[];
}

@Component({
  selector: 'app-investments-payback',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="space-y-6 p-8" style="background:var(--t-bg)">
      <section class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Financials</p>
          <h1 class="mt-1 text-2xl font-black text-[var(--t-text-primary)]">Investments & Payback</h1>
        </div>
        <div class="flex flex-wrap items-end gap-3">
          <label class="grid gap-1">
            <span class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Value Year</span>
            <input type="number" min="2020" max="2060" class="input-field w-28 py-2 text-xs" [ngModel]="valueYear()" (ngModelChange)="setValueYear($event)" aria-label="Payback value year">
          </label>
          <label class="grid gap-1">
            <span class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Scenario</span>
            <select class="input-field w-36 py-2 text-xs" [ngModel]="scenario()" (ngModelChange)="setScenario($event)" aria-label="Payback scenario">
              <option value="plan_base">Plan Base</option>
              <option value="plan_high">Plan High</option>
              <option value="actual">Actual</option>
            </select>
          </label>
          <button type="button" class="btn-secondary px-4 py-2 text-[10px]" (click)="load()" [disabled]="loading()" aria-label="Refresh investments and payback">{{ loading() ? 'Loading...' : 'Refresh' }}</button>
        </div>
      </section>

      <div class="sr-only" aria-live="polite">{{ loading() ? 'Loading investments and payback data' : loadError() || (response() ? 'Investments and payback data loaded' : '') }}</div>

      @if (loading()) {
        <section data-testid="payback-loading" class="border border-[var(--t-border)] bg-[var(--t-surface)] p-8" aria-busy="true">
          <p class="text-sm font-bold text-[var(--t-text-secondary)]">Loading governed portfolio values…</p>
        </section>
      } @else if (loadError()) {
        <section data-testid="payback-error" role="alert" class="border border-red-500/30 bg-red-500/10 p-6">
          <h2 class="text-sm font-black uppercase tracking-widest text-red-500">Payback data unavailable</h2>
          <p class="mt-2 text-sm text-[var(--t-text-secondary)]">{{ loadError() }}</p>
          <button type="button" class="btn-secondary mt-4 px-4 py-2 text-[10px]" (click)="load()" aria-label="Retry investments and payback request">Retry</button>
        </section>
      } @else if (response()) {
      <section data-testid="payback-context" class="grid gap-3 border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-4 text-xs md:grid-cols-4">
        <div><span class="block text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Source</span><span class="mt-1 block font-bold text-[var(--t-text-primary)]">Governed financial metric values</span></div>
        <div><span class="block text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Scenario</span><span class="mt-1 block font-bold text-[var(--t-text-primary)]">{{ scenarioLabel() }}</span></div>
        <div><span class="block text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Value year / currency</span><span class="mt-1 block font-bold text-[var(--t-text-primary)]">{{ response()?.value_year || 'Latest available' }} / {{ reportingCurrency() }}</span></div>
        <div><span class="block text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Loaded</span><span class="mt-1 block font-bold text-[var(--t-text-primary)]">{{ loadedAt() | date:'medium' }}</span></div>
      </section>

      <section class="grid gap-4 md:grid-cols-5">
        <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-4">
          <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">One-off Investment</p>
          <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ formatMoney(summary().one_off_investment) }}</p>
        </div>
        <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-4">
          <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Net Run-rate Value</p>
          <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ formatMoney(summary().net_run_rate_value) }}</p>
        </div>
        <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-4">
          <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Portfolio Payback</p>
          <p class="mt-2 text-xl font-black text-[var(--t-accent)]">{{ summary().payback_label || 'N/A' }}</p>
        </div>
        <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-4">
          <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">With Payback</p>
          <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ summary().initiatives_with_payback || 0 }}</p>
        </div>
        <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-4">
          <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Not Reached</p>
          <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ summary().initiatives_not_reached || 0 }}</p>
        </div>
      </section>

      <section class="card overflow-hidden">
        <div class="flex items-center justify-between border-b border-[var(--t-border)] px-5 py-4">
          <div>
            <h2 class="text-sm font-black uppercase tracking-widest text-[var(--t-text-primary)]">Initiative Payback Ranking</h2>
            <p class="mt-1 text-[10px] font-bold uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ response()?.value_year || 'Latest year' }} / {{ scenarioLabel() }}</p>
          </div>
          <a routerLink="/financials/initiative-portfolio" class="btn-ghost px-3 py-2 text-[10px]">Initiative Portfolio</a>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-[var(--t-border)] text-left text-xs">
            <thead class="bg-[var(--t-surface-raised)] text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
              <tr>
                <th class="px-4 py-3">Initiative</th>
                <th class="px-4 py-3">Workstream</th>
                <th class="px-4 py-3 text-right">Benefits</th>
                <th class="px-4 py-3 text-right">Recurring Costs</th>
                <th class="px-4 py-3 text-right">One-off Investment</th>
                <th class="px-4 py-3 text-right">Net Run-rate</th>
                <th class="px-4 py-3 text-right">Payback</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[var(--t-border)]">
              @for (row of rows(); track row.initiative_id) {
                <tr class="hover:bg-[var(--t-surface-raised)]">
                  <td class="px-4 py-3">
                    <a [routerLink]="['/initiatives', row.initiative_id]" class="font-black text-[var(--t-text-primary)] hover:text-[var(--t-accent)]">{{ row.initiative_code || '-' }} · {{ row.initiative_name }}</a>
                    <p class="mt-1 text-[10px] font-bold uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ row.stage || 'Unstaged' }}</p>
                  </td>
                  <td class="px-4 py-3">{{ row.workstream_name || '-' }}</td>
                  <td class="px-4 py-3 text-right">{{ formatMoney(row.benefits_total) }}</td>
                  <td class="px-4 py-3 text-right">{{ formatMoney(row.recurring_costs) }}</td>
                  <td class="px-4 py-3 text-right">{{ formatMoney(row.one_off_investment) }}</td>
                  <td class="px-4 py-3 text-right font-black text-[var(--t-text-primary)]">{{ formatMoney(row.net_run_rate_value) }}</td>
                  <td class="px-4 py-3 text-right font-black" [ngClass]="row.payback_status === 'not_reached' ? 'text-red-700 dark:text-red-300' : 'text-[var(--t-accent)]'">{{ row.payback_label }}</td>
                </tr>
              } @empty {
                <tr>
                  <td colspan="7" class="px-4 py-8 text-center text-sm font-bold text-[var(--t-text-secondary)]">No investment or run-rate value data is available.</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
      }
    </div>
  `,
})
export class InvestmentsPaybackComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly reportingContext = inject(TenantReportingContextService);
  response = signal<PaybackResponse | null>(null);
  valueYear = signal<number | null>(null);
  scenario = signal('plan_base');
  loading = signal(false);
  loadError = signal<string | null>(null);
  loadedAt = signal<Date | null>(null);

  ngOnInit(): void {
    this.reportingContext.ensureLoaded();
    this.load();
  }

  summary(): PaybackSummary {
    return this.response()?.summary || {
      benefits_total: '0',
      recurring_costs: '0',
      one_off_investment: '0',
      net_run_rate_value: '0',
      payback_label: 'N/A',
      initiatives_with_payback: 0,
      initiatives_not_reached: 0,
    };
  }

  rows(): PaybackRow[] {
    return this.response()?.rows || [];
  }

  setValueYear(value: number | string): void {
    const numeric = Number(value || 0);
    this.valueYear.set(numeric > 0 ? numeric : null);
    this.load();
  }

  setScenario(value: string): void {
    this.scenario.set(value || 'plan_base');
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    const params: Record<string, string | number> = { scenario: this.scenario() };
    if (this.valueYear()) params['value_year'] = this.valueYear() as number;
    this.api.get<PaybackResponse>('/portfolio/investments-payback', params).subscribe({
      next: response => {
        this.response.set(response);
        this.loadedAt.set(new Date());
        this.loading.set(false);
      },
      error: error => {
        this.response.set(null);
        this.loadedAt.set(null);
        this.loadError.set(error?.error?.detail || 'The governed financial values could not be loaded. No zero or empty result has been inferred.');
        this.loading.set(false);
      },
    });
  }

  reportingCurrency(): string {
    return this.reportingContext.currency() || 'Loading';
  }

  scenarioLabel(): string {
    return this.scenario() === 'actual'
      ? 'Actual'
      : this.scenario() === 'plan_high'
        ? 'Plan High'
        : 'Plan Base';
  }

  formatMoney(value: string | number | null | undefined): string {
    return this.reportingContext.formatMoney(value);
  }
}
