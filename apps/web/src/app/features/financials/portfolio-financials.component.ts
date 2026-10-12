import { Subscription } from 'rxjs';
import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { financialModeUsesActuals, resolveFinancialMode, type FinancialModeDescriptor } from './financials-view.models';
import { PortfolioFinancialTrendComponent } from './portfolio-financial-trend.component';
import { DashboardWidgetGridComponent } from '../dashboard/dashboard-widget-grid.component';
import { DashboardWidgetDirective } from '../dashboard/dashboard-widget.directive';

type Granularity = 'monthly' | 'quarterly' | 'yearly';

interface SummaryCard {
  key: string;
  label: string;
  plan: string;
  actual: string;
  variance: string;
}

interface PeriodRow {
  period: string;
  year: number;
  quarter: number | null;
  month: number | null;
  benefits_plan: string;
  benefits_actual: string;
  benefits_variance: string;
  benefits_variance_status: 'positive' | 'negative' | 'zero';
  recurring_costs_plan: string;
  recurring_costs_actual: string;
  recurring_costs_variance: string;
  recurring_costs_variance_status: 'positive' | 'negative' | 'zero';
  one_off_costs_plan: string;
  one_off_costs_actual: string;
  one_off_costs_variance: string;
  one_off_costs_variance_status: 'positive' | 'negative' | 'zero';
  total_costs_plan: string;
  total_costs_actual: string;
  total_costs_variance: string;
  total_costs_variance_status: 'positive' | 'negative' | 'zero';
  net_value_plan: string;
  net_value_actual: string;
  net_value_variance: string;
  net_value_variance_status: 'positive' | 'negative' | 'zero';
}

interface BreakdownRow {
  key: string;
  label: string;
  group_label?: string | null;
  plan: string;
  actual: string;
  variance: string;
}

interface PortfolioFinancialsResponse {
  granularity: Granularity;
  reporting_currency?: string;
  fiscal_year_start_month?: number;
  selected_year?: number | null;
  available_years?: number[];
  summary: SummaryCard[];
  periods: PeriodRow[];
  broader_period_totals: PeriodRow[];
  cost_breakdown: BreakdownRow[];
  metric_breakdown: BreakdownRow[];
  target_summary?: PortfolioTargetSummary | null;
  financial_mode?: unknown;
}

interface PortfolioTargetSummary {
  baseline_year: number | null;
  target_year: number | null;
  baseline_revenue: string;
  revenue_uplift_plan: string;
  target_revenue_plan: string;
  baseline_gross_margin: string;
  gross_margin_uplift_plan: string;
  target_gross_margin_plan: string;
  target_gross_margin_rate_plan: string | null;
}

interface CostLineContribution {
  id: string;
  name: string;
  category_key: string;
  category_label?: string | null;
  is_recurring: boolean;
  plan: string;
  actual: string;
}

interface BenefitLineContribution {
  id: string;
  name: string;
  metric_key: string;
  metric_label: string;
  benefit_class?: string | null;
  plan: string;
  actual: string;
  variance: string;
  validation_status?: BenefitValidationStatus;
  evidence_url?: string | null;
  evidence_label?: string | null;
}

interface InitiativeContribution {
  initiative_id: string;
  initiative_name: string;
  benefits_plan: string;
  benefits_actual: string;
  recurring_costs_plan: string;
  recurring_costs_actual: string;
  one_off_costs_plan: string;
  one_off_costs_actual: string;
  total_costs_plan: string;
  total_costs_actual: string;
  net_value_plan: string;
  net_value_actual: string;
  benefit_lines: BenefitLineContribution[];
  cost_lines: CostLineContribution[];
}

interface ContributorsResponse {
  period: string;
  granularity: Granularity;
  contributors: InitiativeContribution[];
}

interface FinancialConfiguration {
  cost_categories?: Array<{ id?: string; key: string; label: string; is_active: boolean }>;
  settings?: { reporting_currency?: string };
}

interface StageGateDefinition {
  id: string;
  label: string;
  from_stage: string;
  to_stage: string;
  is_active: boolean;
}

interface ValueRampPeriod extends PeriodRow {
  cumulative_net_value_plan: string;
  cumulative_net_value_actual: string;
}

interface ValueRampResponse {
  granularity: Granularity;
  run_rate_year: number | null;
  as_of_date: string | null;
  stage: string | null;
  periods: ValueRampPeriod[];
  in_year: SummaryCard[];
  financial_mode?: unknown;
}

interface AnnualBaselineValue {
  metric_definition_id: string;
  metric_key?: string | null;
  metric_label?: string | null;
  baseline_year: number;
  value: string;
}

interface TenantAnnualBaselineResponse {
  values: AnnualBaselineValue[];
}

type ValueBridgeBasis = 'all_years' | 'in_year' | 'target_year_run_rate' | 'cumulative';
type BenefitValidationStatus = 'draft' | 'submitted' | 'finance_validated' | 'rejected';

interface ValueBridgeCase {
  benefits_total: string;
  costs_recurring: string;
  costs_one_off: string;
  costs_total: string;
  net: string;
}

interface ValueBridgeRow {
  key: string;
  label: string;
  base_case: string;
  high_case: string;
  actual: string;
}

interface ValueBridgeResponse {
  basis: ValueBridgeBasis;
  basis_label: string;
  year?: number | null;
  base_case: ValueBridgeCase;
  high_case: ValueBridgeCase;
  actual: ValueBridgeCase;
  rows: ValueBridgeRow[];
}

@Component({
  selector: 'app-portfolio-financials',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    PortfolioFinancialTrendComponent,
    DashboardWidgetGridComponent,
    DashboardWidgetDirective,
  ],
  template: `
    <div class="min-h-screen p-8 space-y-8" style="background:var(--t-bg)">
      @if (loadError()) {
        <section class="border border-red-500/40 bg-red-500/10 p-6" role="alert" data-testid="portfolio-financials-load-error">
          <p class="text-xs font-black uppercase tracking-widest text-red-600">Financial data unavailable</p>
          <p class="mt-2 text-sm font-semibold text-[var(--t-text-primary)]">{{ loadError() }}</p>
          <button type="button" class="btn-secondary mt-5 text-sm" (click)="load()" [disabled]="loading()" aria-label="Retry portfolio financial data">
            {{ loading() ? 'Retrying...' : 'Try again' }}
          </button>
        </section>
      }
      <div class="contents" [class.hidden]="!!loadError()">
      <header class="flex flex-wrap items-end justify-between gap-5 border-b border-[var(--t-border)] pb-6">
        <div>
          <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Portfolio Office</p>
          <h1 class="mt-2 text-3xl font-black text-[var(--t-text-primary)]">Financial Dashboard<span class="text-[var(--t-blue-light)]">.</span></h1>
          <p class="mt-2 max-w-3xl text-sm leading-6 text-[var(--t-text-secondary)]">
            Read-only portfolio value, investment, cost, target, and actual performance with governed operational drill-through.
          </p>
          <div class="mt-3 inline-flex items-center gap-2 border border-[var(--t-border)] bg-[var(--t-surface-raised)] px-3 py-2">
            <span class="text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Data Basis</span>
            <span class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Plan · Actuals · Original Baseline</span>
          </div>
        </div>
        <div class="flex flex-wrap items-center justify-end gap-3">
          <div class="inline-flex border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-1">
            @for (option of granularities; track option.id) {
              <button
                type="button"
                class="px-3 py-2 text-[10px] font-black uppercase tracking-widest"
                [class.bg-[var(--t-primary)]]="granularity() === option.id"
                [class.text-white]="granularity() === option.id"
                [class.text-[var(--t-text-secondary)]]="granularity() !== option.id"
                [attr.aria-pressed]="granularity() === option.id"
                (click)="setGranularity(option.id)">
                {{ option.label }}
              </button>
            }
          </div>
          <button
            type="button"
            class="border px-3 py-2 text-[10px] font-black uppercase tracking-widest"
            [class.border-[var(--t-accent)]]="showBenefits()"
            [class.bg-[var(--t-accent-soft)]]="showBenefits()"
            [class.text-[var(--t-accent)]]="showBenefits()"
            [class.border-[var(--t-border)]]="!showBenefits()"
            [class.text-[var(--t-text-secondary)]]="!showBenefits()"
            [attr.aria-pressed]="showBenefits()"
            (click)="showBenefits.set(!showBenefits())">
            Benefits {{ showBenefits() ? 'On' : 'Off' }}
          </button>
          <button
            type="button"
            class="border px-3 py-2 text-[10px] font-black uppercase tracking-widest"
            [class.border-[var(--t-accent)]]="showActuals()"
            [class.bg-[var(--t-accent-soft)]]="showActuals()"
            [class.text-[var(--t-accent)]]="showActuals()"
            [class.border-[var(--t-border)]]="!showActuals()"
            [class.text-[var(--t-text-secondary)]]="!showActuals()"
            [class.opacity-50]="!actualsAvailable()"
            [class.cursor-not-allowed]="!actualsAvailable()"
            [attr.aria-pressed]="showActuals()"
            [disabled]="!actualsAvailable()"
            (click)="showActuals.set(!showActuals())">
            Actuals {{ actualsAvailable() ? (showActuals() ? 'On' : 'Off') : 'Unavailable' }}
          </button>
          <input class="input-field w-28 py-2 text-xs" type="number" [ngModel]="effectiveYear()" (ngModelChange)="setYear($event)" aria-label="Filter financial year">
          <input class="input-field w-40 py-2 text-xs" type="date" [ngModel]="asOfDate()" (ngModelChange)="setAsOfDate($event)" aria-label="Plan as-of date">
          <select class="input-field w-52 py-2 text-xs" [ngModel]="stage()" (ngModelChange)="setStage($event)" aria-label="Filter stage">
            <option value="">All stages</option>
            @for (option of stageOptions(); track option.id) {
              <option [value]="option.id">{{ option.label }}</option>
            }
          </select>
          <select class="input-field w-48 py-2 text-xs" [ngModel]="categoryKey()" (ngModelChange)="setCategory($event)" aria-label="Filter cost category">
            <option value="">All categories</option>
            @for (category of costCategories(); track category.key) {
              <option [value]="category.key">{{ category.label }}</option>
            }
          </select>
          <select class="input-field w-56 py-2 text-xs" [ngModel]="valueBridgeBasis()" (ngModelChange)="setValueBridgeBasis($event)" aria-label="Select value bridge basis">
            @for (option of valueBridgeBasisOptions; track option.id) {
              <option [value]="option.id">{{ option.label }}</option>
            }
          </select>
          <a routerLink="/financials/benefits-register" class="btn-ghost px-3 py-2 text-[10px] font-black uppercase tracking-widest">Benefits Register</a>
          <button type="button" class="btn-secondary px-3 py-2 text-[10px]" [disabled]="exportingBoardPack()" (click)="exportBoardPack()" aria-label="Export board pack">
            <span class="material-icons text-sm">download</span>
            Board Pack
          </button>
        </div>
      </header>

      <app-dashboard-widget-grid dashboardKey="financial">
        <ng-template dashboardWidget="financial_position" widgetTitle="Financial position" widgetDescription="Plan, actual and variance at a glance" [widgetRequired]="true" widgetDefaultSize="full">
          <section class="grid gap-px border border-[var(--t-border)] bg-[var(--t-border)] md:grid-cols-3" data-testid="financial-position-widget">
            @for (card of visibleSummaryCards().slice(0, 3); track card.key) {
              <div class="bg-[var(--t-surface)] p-5">
                <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ card.label }}</p>
                <p class="mt-3 text-2xl font-black text-[var(--t-text-primary)]">{{ formatMoney(card.plan) }}</p>
                <p class="mt-1 text-xs font-bold text-[var(--t-text-secondary)]">Plan</p>
                @if (showActuals()) {<p class="mt-3 border-t border-[var(--t-border)] pt-3 text-xs font-bold">{{ formatMoney(card.actual) }} actual · {{ formatMoney(card.variance) }} variance</p>}
              </div>
            }
          </section>
        </ng-template>

        <ng-template dashboardWidget="benefit_realization" widgetTitle="Benefit realization" widgetDescription="Planned and realized portfolio benefits" [widgetRequired]="true" widgetDefaultSize="wide">
          <section class="card h-full p-6">
            <div class="flex items-start justify-between gap-4"><div><p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Benefit realization</p><h2 class="mt-1 text-lg font-black">Plan versus actual</h2></div><a routerLink="/financials/benefit-tracking" class="text-xs font-black text-[var(--t-accent)]">Open ledger →</a></div>
            <div class="mt-5 grid gap-3 sm:grid-cols-2">
              @for (card of visibleSummaryCards().slice(0, 2); track card.key) {<div class="bg-[var(--t-surface-raised)] p-4"><p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ card.label }}</p><p class="mt-2 text-xl font-black">{{ formatMoney(card.plan) }}</p><p class="mt-1 text-xs text-[var(--t-text-secondary)]">{{ formatMoney(card.actual) }} actual</p></div>}
            </div>
          </section>
        </ng-template>

        <ng-template dashboardWidget="investment_payback" widgetTitle="Investment and payback" widgetDescription="Investment recovery and payback ranking" [widgetRequired]="true" widgetDefaultSize="medium">
          <section class="card h-full p-6">
            <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Investment discipline</p><h2 class="mt-1 text-lg font-black">Payback and value</h2>
            <p class="mt-3 text-xs leading-5 text-[var(--t-text-secondary)]">Compare investment, cumulative value and expected payback across initiatives. Entry and maintenance remain in Financial Operations.</p>
            <a routerLink="/financials/investments-payback" class="btn-secondary mt-5 inline-flex text-xs">View payback analysis</a>
          </section>
        </ng-template>

        <ng-template dashboardWidget="waterline" widgetTitle="Value waterline" widgetDescription="Locked target versus current value" [widgetRequired]="true" widgetDefaultSize="wide">
          <section class="executive-surface h-full p-6">
            <div class="flex items-start justify-between gap-4"><div><p class="text-[10px] font-black uppercase tracking-widest text-white/60">Bankable value</p><h2 class="mt-1 text-xl font-black">Waterline and target locks</h2></div><a routerLink="/financials/waterline" class="border border-white/30 px-3 py-2 text-xs font-black hover:bg-white/10">Inspect →</a></div>
            @if (targetSummary(); as target) {<div class="mt-6 grid grid-cols-2 gap-px bg-white/20"><div class="bg-[var(--t-primary)] p-4"><p class="text-[9px] uppercase tracking-widest text-white/60">Target revenue</p><p class="mt-2 text-xl font-black">{{ formatMoney(target.target_revenue_plan) }}</p></div><div class="bg-[var(--t-primary)] p-4"><p class="text-[9px] uppercase tracking-widest text-white/60">Target margin</p><p class="mt-2 text-xl font-black">{{ formatMoney(target.target_gross_margin_plan) }}</p></div></div>} @else {<p class="mt-5 text-xs text-white/70">No locked portfolio target is available for the selected year.</p>}
          </section>
        </ng-template>

        <ng-template dashboardWidget="financial_trend" widgetTitle="Financial trend" widgetDescription="Benefits, costs and net value over time" widgetDefaultSize="wide">
          <app-portfolio-financial-trend [rows]="response()?.periods || []" [granularity]="granularity()" [showActuals]="showActuals()" [currency]="reportingCurrency()" [baselineValue]="grossMarginBaselinePerPeriod()" [baselineLabel]="trendBaselineLabel()" (periodSelected)="openTrendPeriod($event)" />
        </ng-template>

        <ng-template dashboardWidget="value_bridge" widgetTitle="Value bridge" widgetDescription="Base, high and actual net value" widgetDefaultSize="medium">
          <section class="card h-full p-6">
            <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Value bridge · {{ valueBridge()?.basis_label || 'All years' }}</p>
            <div class="mt-5 grid gap-3"><div class="bg-[var(--t-surface-raised)] p-3"><p class="text-[9px] uppercase tracking-widest">Base net</p><p class="mt-1 text-lg font-black">{{ valueBridge() ? formatMoney(valueBridge()!.base_case.net) : 'Unavailable' }}</p></div><div class="bg-[var(--t-surface-raised)] p-3"><p class="text-[9px] uppercase tracking-widest">High net</p><p class="mt-1 text-lg font-black">{{ valueBridge() ? formatMoney(valueBridge()!.high_case.net) : 'Unavailable' }}</p></div><div class="bg-[var(--t-surface-raised)] p-3"><p class="text-[9px] uppercase tracking-widest">Actual net</p><p class="mt-1 text-lg font-black">{{ valueBridge() ? formatMoney(valueBridge()!.actual.net) : 'Unavailable' }}</p></div></div>
          </section>
        </ng-template>

        <ng-template dashboardWidget="cost_breakdown" widgetTitle="Cost breakdown" widgetDescription="Portfolio cost categories" widgetDefaultSize="medium">
          <section class="card h-full p-6"><div class="flex justify-between"><h2 class="text-lg font-black">Cost breakdown</h2><a routerLink="/shared-costs" class="text-xs font-black text-[var(--t-accent)]">Shared costs →</a></div><div class="mt-4 space-y-3">@for (row of (response()?.cost_breakdown || []).slice(0, 5); track row.key) {<div class="border-l-2 border-[var(--t-blue-light)] pl-3"><p class="text-xs font-black">{{ row.label }}</p><p class="text-xs text-[var(--t-text-secondary)]">{{ formatMoney(row.plan) }} plan</p></div>} @empty {<p class="text-xs text-[var(--t-text-tertiary)]">No costs match the selected filters.</p>}</div></section>
        </ng-template>

        <ng-template dashboardWidget="value_matrix" widgetTitle="Initiative value matrix" widgetDescription="Portfolio value by initiative" widgetDefaultSize="full">
          <section class="border border-[var(--t-border)] bg-[var(--t-surface)] p-6">
            <div class="grid gap-5 md:grid-cols-[1fr_auto] md:items-center"><div><p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Portfolio drill-through</p><h2 class="mt-1 text-xl font-black">Initiative Portfolio</h2><p class="mt-2 text-xs leading-5 text-[var(--t-text-secondary)]">Open the unchanged initiative portfolio to compare stage, value, cost, payback and ownership at initiative level.</p></div><a routerLink="/financials/initiative-portfolio" class="btn-primary text-xs">Open Initiative Portfolio</a></div>
          </section>
        </ng-template>
      </app-dashboard-widget-grid>

      @if (hasPortfolioBaseline()) {
        <section class="grid gap-4 md:grid-cols-3">
          <div class="border border-[var(--t-border)] bg-[var(--t-primary)] p-5 text-white shadow-sm">
            <p class="text-[9px] font-black uppercase tracking-widest text-white/70">FY{{ portfolioBaselineYear() }} Portfolio Baseline</p>
            <p class="mt-4 text-2xl font-black">{{ formatMoney(annualRevenueBaseline()) }}</p>
            <p class="mt-1 text-[9px] font-black uppercase tracking-widest text-white/70">Annual revenue</p>
          </div>
          <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-5 shadow-sm">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">FY{{ portfolioBaselineYear() }} Portfolio Baseline</p>
            <p class="mt-4 text-2xl font-black text-[var(--t-text-primary)]">{{ formatMoney(annualGrossMarginBaseline()) }}</p>
            <p class="mt-1 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Annual gross margin</p>
          </div>
          <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-5 shadow-sm">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Baseline Margin Rate</p>
            <p class="mt-4 text-2xl font-black text-[var(--t-text-primary)]">{{ baselineGrossMarginRateLabel() }}</p>
            <p class="mt-1 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Gross margin / revenue</p>
          </div>
        </section>
      }

      @if (targetSummary(); as target) {
        <section class="border border-[var(--t-border)] bg-[var(--t-surface)] shadow-sm" data-testid="portfolio-target-summary">
          <div class="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--t-border)] px-5 py-4">
            <div>
              <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Baseline-to-target bridge</p>
              <h2 class="mt-1 text-lg font-black text-[var(--t-text-primary)]">FY{{ target.target_year }} Portfolio Targets</h2>
              <p class="mt-1 text-xs font-bold text-[var(--t-text-secondary)]">
                Absolute business targets derived from the FY{{ target.baseline_year }} tenant baseline and selected-year initiative uplifts.
              </p>
            </div>
            <span class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] px-3 py-2 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
              Plan base · full portfolio
            </span>
          </div>
          <div class="grid gap-px bg-[var(--t-border)] md:grid-cols-3">
            <div class="bg-[var(--t-primary)] p-5 text-white" data-testid="target-revenue-card">
              <p class="text-[9px] font-black uppercase tracking-widest text-white/70">FY{{ target.target_year }} Target Revenue</p>
              <p class="mt-4 text-2xl font-black">{{ formatMoney(target.target_revenue_plan) }}</p>
              <p class="mt-2 text-[10px] font-bold text-white/70">
                {{ formatMoney(target.baseline_revenue) }} baseline + {{ formatMoney(target.revenue_uplift_plan) }} revenue uplift
              </p>
            </div>
            <div class="bg-[var(--t-surface)] p-5" data-testid="target-gross-margin-card">
              <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">FY{{ target.target_year }} Target Gross Margin</p>
              <p class="mt-4 text-2xl font-black text-[var(--t-text-primary)]">{{ formatMoney(target.target_gross_margin_plan) }}</p>
              <p class="mt-2 text-[10px] font-bold text-[var(--t-text-secondary)]">
                {{ formatMoney(target.baseline_gross_margin) }} baseline + {{ formatMoney(target.gross_margin_uplift_plan) }} margin uplift
              </p>
            </div>
            <div class="bg-[var(--t-surface)] p-5" data-testid="target-gross-margin-rate-card">
              <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">FY{{ target.target_year }} Target Margin Rate</p>
              <p class="mt-4 text-2xl font-black text-[var(--t-text-primary)]">{{ formatPercentage(target.target_gross_margin_rate_plan) }}</p>
              <p class="mt-2 text-[10px] font-bold text-[var(--t-text-secondary)]">Target gross margin / target revenue</p>
            </div>
          </div>
          <p class="border-t border-[var(--t-border)] bg-[var(--t-surface-raised)] px-5 py-3 text-[10px] font-bold leading-5 text-[var(--t-text-tertiary)]">
            Cost savings contribute to Benefits and Net Run-rate Value below; they are not added to Target Gross Margin.
          </p>
        </section>
      }

      <section class="grid gap-4" [class.md:grid-cols-5]="showBenefits()" [class.md:grid-cols-3]="!showBenefits()">
        @for (card of visibleSummaryCards(); track card.key) {
          <div class="border border-[var(--t-border)] bg-[var(--t-surface)] p-5 shadow-sm">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ card.label }}</p>
            <p class="mt-4 text-2xl font-black text-[var(--t-text-primary)]">{{ formatMoney(card.plan) }}</p>
            <p class="mt-1 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Plan</p>
            @if (showActuals()) {
              <div class="mt-4 grid grid-cols-2 gap-2 border-t border-[var(--t-border)] pt-3 text-xs">
                <div>
                  <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Actual</p>
                  <p class="font-bold text-[var(--t-text-secondary)]">{{ formatMoney(card.actual) }}</p>
                </div>
                <div>
                  <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Variance</p>
                  <p class="font-bold" [class.text-emerald-600]="parseMoney(card.variance) >= 0" [class.text-red-500]="parseMoney(card.variance) < 0">{{ formatMoney(card.variance) }}</p>
                </div>
              </div>
            }
          </div>
        }
      </section>

      <app-portfolio-financial-trend
        [rows]="response()?.periods || []"
        [granularity]="granularity()"
        [showActuals]="showActuals()"
        [currency]="reportingCurrency()"
        [baselineValue]="grossMarginBaselinePerPeriod()"
        [baselineLabel]="trendBaselineLabel()"
        (periodSelected)="openTrendPeriod($event)" />

      @if (boardPackError()) {
        <div class="border border-red-500/30 p-4 text-sm text-red-500" role="alert">{{ boardPackError() }}<button type="button" class="btn-secondary ml-4" (click)="exportBoardPack()" aria-label="Retry board pack export">Retry export</button></div>
      }
      @if (valueBridgeError()) {
        <div class="border border-red-500/30 p-4 text-sm text-red-500" role="alert">{{ valueBridgeError() }}<button type="button" class="btn-secondary ml-4" (click)="loadValueBridge()" aria-label="Retry loading value bridge">Retry value bridge</button></div>
      }
      @if (valueRampError()) {
        <div class="border border-red-500/30 p-4 text-sm text-red-500" role="alert">{{ valueRampError() }}<button type="button" class="btn-secondary ml-4" (click)="loadValueRamp()" aria-label="Retry loading value ramp">Retry value ramp</button></div>
      }
      <section class="grid gap-6 xl:grid-cols-[1fr_1.4fr]">
        <div class="card p-5">
          <div class="flex items-start justify-between gap-4">
            <div>
              <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">In-year value</p>
              <h2 class="mt-1 text-lg font-black text-[var(--t-text-primary)]">{{ effectiveYear() || 'All years' }}</h2>
            </div>
            <span class="border border-[var(--t-border)] px-2 py-1 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
              {{ selectedStageLabel() }}
            </span>
          </div>
          <div class="mt-5 grid gap-3 sm:grid-cols-2">
            @for (card of valueRamp()?.in_year || []; track card.key) {
              <div class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-4">
                <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ card.label }}</p>
                <p class="mt-2 text-lg font-black text-[var(--t-text-primary)]">{{ formatMoney(card.plan) }}</p>
                @if (showActuals()) {
                  <p class="mt-1 text-xs font-bold text-[var(--t-text-secondary)]">
                    {{ formatMoney(card.actual) }} actual · {{ formatMoney(card.variance) }} variance
                  </p>
                }
              </div>
            } @empty {
              <p class="text-sm font-bold text-[var(--t-text-secondary)]">No in-year value is available for the selected filters.</p>
            }
          </div>
        </div>

        <div class="card overflow-hidden">
          <div class="border-b border-[var(--t-border)] p-5">
            <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Run-rate value ramp</p>
            <h2 class="mt-1 text-lg font-black text-[var(--t-text-primary)]">Cumulative net value</h2>
            <p class="mt-2 text-xs font-bold text-[var(--t-text-secondary)]">
              {{ valueRamp()?.periods?.length || 0 }} periods
              @if (asOfDate()) {
                <span> · as of {{ asOfDate() }}</span>
              }
            </p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[680px] text-left text-xs">
              <thead class="bg-[var(--t-surface-raised)] text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
                <tr>
                  <th class="px-4 py-3">Period</th>
                  <th class="px-4 py-3">Net Plan</th>
                  @if (showActuals()) {
                    <th class="px-4 py-3">Net Actual</th>
                  }
                  <th class="px-4 py-3">Cumulative Plan</th>
                  @if (showActuals()) {
                    <th class="px-4 py-3">Cumulative Actual</th>
                  }
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--t-border)]">
                @for (row of valueRamp()?.periods || []; track row.period) {
                  <tr>
                    <td class="px-4 py-3 font-black text-[var(--t-text-primary)]">{{ row.period }}</td>
                    <td class="px-4 py-3">{{ formatMoney(row.net_value_plan) }}</td>
                    @if (showActuals()) {
                      <td class="px-4 py-3">{{ formatMoney(row.net_value_actual) }}</td>
                    }
                    <td class="px-4 py-3 font-black text-[var(--t-accent)]">{{ formatMoney(row.cumulative_net_value_plan) }}</td>
                    @if (showActuals()) {
                      <td class="px-4 py-3 font-black text-[var(--t-accent)]">{{ formatMoney(row.cumulative_net_value_actual) }}</td>
                    }
                  </tr>
                } @empty {
                  <tr>
                    <td class="px-4 py-8 text-sm font-bold text-[var(--t-text-secondary)]" [attr.colspan]="showActuals() ? 5 : 3">No value ramp is available for the selected filters.</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="card overflow-hidden">
        <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--t-border)] p-5">
          <div>
            <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Value Bridge</p>
            <h2 class="mt-1 text-lg font-black text-[var(--t-text-primary)]">{{ valueBridge()?.basis_label || 'All years' }}</h2>
          </div>
          <span class="border border-[var(--t-border)] px-2 py-1 text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
            Plan base · high · actual
          </span>
        </div>
        <div class="grid gap-4 p-5 md:grid-cols-3">
          <div class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-4">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Base Net</p>
            <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ valueBridge() ? formatMoney(valueBridge()!.base_case.net) : 'Unavailable' }}</p>
          </div>
          <div class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-4">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">High Net</p>
            <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ valueBridge() ? formatMoney(valueBridge()!.high_case.net) : 'Unavailable' }}</p>
          </div>
          <div class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-4">
            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Actual Net</p>
            <p class="mt-2 text-xl font-black text-[var(--t-text-primary)]">{{ valueBridge() ? formatMoney(valueBridge()!.actual.net) : 'Unavailable' }}</p>
          </div>
        </div>
      </section>

      <section class="grid gap-6 xl:grid-cols-[1.4fr_0.8fr]">
        <div class="card overflow-hidden">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--t-border)] p-5">
            <h2 class="text-base font-black text-[var(--t-text-primary)]">{{ showActuals() ? 'Plan vs Actuals' : 'Planned Financials' }}</h2>
            <span class="text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ granularity() }} · click a row for initiatives</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full min-w-[900px] text-left text-xs">
              <thead class="bg-[var(--t-surface-raised)] text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
                <tr>
                  <th class="px-4 py-3">Period</th>
                  @if (showBenefits()) {
                    <th class="px-4 py-3">Benefits Plan</th>
                    @if (showActuals()) {
                      <th class="px-4 py-3">Benefits Actual</th>
                      <th class="px-4 py-3">Benefits Var</th>
                    }
                  }
                  <th class="px-4 py-3">Recurring Plan</th>
                  @if (showActuals()) {
                    <th class="px-4 py-3">Recurring Actual</th>
                    <th class="px-4 py-3">Recurring Var</th>
                  }
                  <th class="px-4 py-3">One-time Plan</th>
                  @if (showActuals()) {
                    <th class="px-4 py-3">One-time Actual</th>
                    <th class="px-4 py-3">One-time Var</th>
                  }
                  <th class="px-4 py-3">Total Plan</th>
                  @if (showActuals()) {
                    <th class="px-4 py-3">Total Actual</th>
                    <th class="px-4 py-3">Total Var</th>
                  }
                  @if (showBenefits()) {
                    <th class="px-4 py-3">Net Run-rate Plan</th>
                    @if (showActuals()) {
                      <th class="px-4 py-3">Net Run-rate Actual</th>
                      <th class="px-4 py-3">Net Run-rate Var</th>
                    }
                  }
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--t-border)]">
                @for (row of response()?.periods || []; track row.period) {
                  <tr
                    class="cursor-pointer hover:bg-[var(--t-surface-raised)]"
                    tabindex="0"
                    role="button"
                    [attr.aria-label]="'Show initiatives for ' + row.period"
                    (click)="openPeriod(row)"
                    (keyup.enter)="openPeriod(row)">
                    <td class="px-4 py-3 font-black text-[var(--t-text-primary)]">{{ row.period }}</td>
                    @if (showBenefits()) {
                      <td class="px-4 py-3">{{ formatMoney(row.benefits_plan) }}</td>
                      @if (showActuals()) {
                        <td class="px-4 py-3">{{ formatMoney(row.benefits_actual) }}</td>
                        <td class="px-4 py-3" [class.text-emerald-600]="row.benefits_variance_status !== 'negative'" [class.text-red-500]="row.benefits_variance_status === 'negative'">{{ formatMoney(row.benefits_variance) }}</td>
                      }
                    }
                    <td class="px-4 py-3">{{ formatMoney(row.recurring_costs_plan) }}</td>
                    @if (showActuals()) {
                      <td class="px-4 py-3">{{ formatMoney(row.recurring_costs_actual) }}</td>
                      <td class="px-4 py-3" [class.text-emerald-600]="row.recurring_costs_variance_status !== 'positive'" [class.text-red-500]="row.recurring_costs_variance_status === 'positive'">{{ formatMoney(row.recurring_costs_variance) }}</td>
                    }
                    <td class="px-4 py-3">{{ formatMoney(row.one_off_costs_plan) }}</td>
                    @if (showActuals()) {
                      <td class="px-4 py-3">{{ formatMoney(row.one_off_costs_actual) }}</td>
                      <td class="px-4 py-3" [class.text-emerald-600]="row.one_off_costs_variance_status !== 'positive'" [class.text-red-500]="row.one_off_costs_variance_status === 'positive'">{{ formatMoney(row.one_off_costs_variance) }}</td>
                    }
                    <td class="px-4 py-3 font-bold">{{ formatMoney(row.total_costs_plan) }}</td>
                    @if (showActuals()) {
                      <td class="px-4 py-3">{{ formatMoney(row.total_costs_actual) }}</td>
                      <td class="px-4 py-3" [class.text-emerald-600]="row.total_costs_variance_status !== 'positive'" [class.text-red-500]="row.total_costs_variance_status === 'positive'">{{ formatMoney(row.total_costs_variance) }}</td>
                    }
                    @if (showBenefits()) {
                      <td class="px-4 py-3 font-black text-[var(--t-accent)]">{{ formatMoney(row.net_value_plan) }}</td>
                      @if (showActuals()) {
                        <td class="px-4 py-3 font-black text-[var(--t-accent)]">{{ formatMoney(row.net_value_actual) }}</td>
                        <td class="px-4 py-3" [class.text-emerald-600]="row.net_value_variance_status !== 'negative'" [class.text-red-500]="row.net_value_variance_status === 'negative'">{{ formatMoney(row.net_value_variance) }}</td>
                      }
                    }
                  </tr>
                }
              </tbody>
            </table>
          </div>
        </div>

        <aside class="space-y-6">
          <div class="card p-5">
            <h2 class="text-base font-black text-[var(--t-text-primary)]">Cost Breakdown</h2>
            <div class="mt-4 space-y-3">
              @for (row of response()?.cost_breakdown || []; track row.key) {
                <div class="border-l-2 border-[var(--t-blue-light)] pl-3">
                  <p class="text-sm font-black text-[var(--t-text-primary)]">{{ row.label }}</p>
                  <p class="text-[10px] uppercase tracking-widest text-[var(--t-text-tertiary)]">{{ row.group_label || 'Category' }}</p>
                  <p class="mt-1 text-xs font-bold text-[var(--t-text-secondary)]">
                    {{ formatMoney(row.plan) }} plan
                    @if (showActuals()) {
                      <span> / {{ formatMoney(row.actual) }} actual</span>
                    }
                  </p>
                </div>
              }
            </div>
          </div>

          @if ((response()?.broader_period_totals || []).length) {
            <div class="card p-5">
              <h2 class="text-base font-black text-[var(--t-text-primary)]">Broader Period Rows</h2>
              <p class="mt-1 text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Shown separately, not allocated</p>
              <div class="mt-4 space-y-3">
                @for (row of response()?.broader_period_totals || []; track row.period) {
                  <button
                    type="button"
                    class="flex w-full items-center justify-between border-b border-[var(--t-border)] pb-2 text-left"
                    (click)="openPeriod(row)"
                    [attr.aria-label]="'Show initiatives for broader period ' + row.period">
                    <span class="text-xs font-black text-[var(--t-text-primary)]">{{ row.period }}</span>
                    <span class="text-xs font-bold text-[var(--t-text-secondary)]">{{ formatMoney(row.total_costs_plan) }}</span>
                  </button>
                }
              </div>
            </div>
          }
        </aside>
      </section>

      @if (selectedPeriod()) {
        <div class="fixed inset-0 z-40 bg-black/40" (click)="closeDrawer()" aria-hidden="true"></div>
        <aside class="fixed right-0 top-0 z-50 h-full w-full max-w-2xl overflow-y-auto border-l border-[var(--t-border)] bg-[var(--t-surface)] p-6 shadow-2xl">
          <div class="flex items-start justify-between gap-4 border-b border-[var(--t-border)] pb-5">
            <div>
              <p class="text-[10px] font-black uppercase tracking-widest text-[var(--t-accent)]">Contributing initiatives</p>
              <h2 class="mt-2 text-2xl font-black text-[var(--t-text-primary)]">{{ selectedPeriod()?.period }}</h2>
            </div>
            <button type="button" class="btn-ghost h-9 w-9 p-0" (click)="closeDrawer()" aria-label="Close contributor drawer">
              <span class="material-icons text-sm">close</span>
            </button>
          </div>

          @if (contributorsLoading()) {
            <div class="py-10 text-sm font-bold text-[var(--t-text-secondary)]">Loading contributors...</div>
          } @else if (contributorsError()) {
            <div class="py-6 text-sm text-red-500" role="alert">{{ contributorsError() }}
              <button type="button" class="btn-secondary mt-3" (click)="openPeriod(selectedPeriod()!)" aria-label="Retry loading contributors">Retry contributors</button>
            </div>
          } @else if (!(contributors()?.contributors || []).length) {
            <div class="py-10 text-sm font-bold text-[var(--t-text-secondary)]">No initiatives contributed to this period under the current filters.</div>
          } @else {
            <div class="mt-6 space-y-5">
              @for (item of contributors()?.contributors || []; track item.initiative_id) {
                <section class="border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-5">
                  <div class="flex items-start justify-between gap-4">
                    <div>
                      <a [routerLink]="['/initiatives', item.initiative_id]" class="text-base font-black text-[var(--t-text-primary)] hover:text-[var(--t-accent)]">
                        {{ item.initiative_name }}
                      </a>
                      <p class="mt-1 text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
                        {{ formatMoney(item.total_costs_plan) }} planned costs
                      </p>
                    </div>
                    @if (showBenefits()) {
                      <div class="text-right">
                        <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Net Plan</p>
                        <p class="text-sm font-black text-[var(--t-accent)]">{{ formatMoney(item.net_value_plan) }}</p>
                      </div>
                    }
                  </div>

                  <div class="mt-5 grid gap-3 text-xs sm:grid-cols-3">
                    @if (showBenefits()) {
                      <div>
                        <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Benefits Plan</p>
                        <p class="font-bold">{{ formatMoney(item.benefits_plan) }}</p>
                      </div>
                    }
                    <div>
                      <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Recurring Plan</p>
                      <p class="font-bold">{{ formatMoney(item.recurring_costs_plan) }}</p>
                    </div>
                    <div>
                      <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">One-time Plan</p>
                      <p class="font-bold">{{ formatMoney(item.one_off_costs_plan) }}</p>
                    </div>
                  </div>

                  @if (showActuals()) {
                    <div class="mt-3 grid gap-3 border-t border-[var(--t-border)] pt-3 text-xs sm:grid-cols-3">
                      @if (showBenefits()) {
                        <div>
                          <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Benefits Actual</p>
                          <p class="font-bold">{{ formatMoney(item.benefits_actual) }}</p>
                        </div>
                      }
                      <div>
                        <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">Recurring Actual</p>
                        <p class="font-bold">{{ formatMoney(item.recurring_costs_actual) }}</p>
                      </div>
                      <div>
                        <p class="text-[9px] font-black uppercase text-[var(--t-text-tertiary)]">One-time Actual</p>
                        <p class="font-bold">{{ formatMoney(item.one_off_costs_actual) }}</p>
                      </div>
                    </div>
                  }

                  @if (item.benefit_lines.length && showBenefits()) {
                    <div class="mt-5 divide-y divide-[var(--t-border)] border-t border-[var(--t-border)] pt-2">
                      @for (line of item.benefit_lines; track line.id + line.metric_key) {
                        <div class="grid gap-2 py-3 text-xs sm:grid-cols-[1fr_auto] sm:items-center">
                          <div>
                            <p class="font-black text-[var(--t-text-primary)]">{{ line.name }}</p>
                            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
                              {{ line.metric_label }} @if (line.benefit_class) { <span>· {{ line.benefit_class }}</span> }
                            </p>
                            <p class="mt-1 text-[9px] font-black uppercase tracking-widest" [class.text-emerald-600]="line.validation_status === 'finance_validated'" [class.text-red-500]="line.validation_status === 'rejected'" [class.text-[var(--t-accent)]]="line.validation_status === 'submitted'" [class.text-[var(--t-text-tertiary)]]="!line.validation_status || line.validation_status === 'draft'">
                              {{ validationStatusLabel(line.validation_status) }}
                              @if (line.evidence_url) {
                                <a [href]="line.evidence_url" target="_blank" rel="noopener" class="ml-2 underline">{{ line.evidence_label || 'Evidence' }}</a>
                              }
                            </p>
                          </div>
                          <p class="font-bold text-[var(--t-text-secondary)]">
                            {{ formatMoney(line.plan) }} plan
                            @if (showActuals()) {
                              <span> / {{ formatMoney(line.actual) }} actual</span>
                            }
                          </p>
                        </div>
                      }
                    </div>
                  }

                  @if (item.cost_lines.length) {
                    <div class="mt-5 divide-y divide-[var(--t-border)] border-t border-[var(--t-border)] pt-2">
                      @for (line of item.cost_lines; track line.id) {
                        <div class="grid gap-2 py-3 text-xs sm:grid-cols-[1fr_auto] sm:items-center">
                          <div>
                            <p class="font-black text-[var(--t-text-primary)]">{{ line.name }}</p>
                            <p class="text-[9px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">
                              {{ line.category_label || line.category_key }} · {{ line.is_recurring ? 'Recurring' : 'One-time' }}
                            </p>
                          </div>
                          <p class="font-bold text-[var(--t-text-secondary)]">
                            {{ formatMoney(line.plan) }} plan
                            @if (showActuals()) {
                              <span> / {{ formatMoney(line.actual) }} actual</span>
                            }
                          </p>
                        </div>
                      }
                    </div>
                  }
                </section>
              }
            </div>
          }
        </aside>
      }
      </div>
    </div>
  `,
})
export class PortfolioFinancialsComponent implements OnInit {
  private readonly api = inject(ApiService);

  response = signal<PortfolioFinancialsResponse | null>(null);
  loading = signal(false);
  loadError = signal<string | null>(null);
  valueRamp = signal<ValueRampResponse | null>(null);
  valueBridge = signal<ValueBridgeResponse | null>(null);
  contributors = signal<ContributorsResponse | null>(null);
  selectedPeriod = signal<PeriodRow | null>(null);
  contributorsLoading = signal(false);
  contributorsError = signal<string | null>(null);
  valueRampError = signal<string | null>(null);
  valueBridgeError = signal<string | null>(null);
  boardPackError = signal<string | null>(null);
  private portfolioRequest?: Subscription;
  private contributorsRequest?: Subscription;
  private valueBridgeRequest?: Subscription;
  private valueRampRequest?: Subscription;
  configuration = signal<FinancialConfiguration | null>(null);
  reportingCurrency = signal('');
  tenantAnnualBaselines = signal<AnnualBaselineValue[]>([]);
  stageGateDefinitions = signal<StageGateDefinition[]>([]);
  granularity = signal<Granularity>('monthly');
  year = signal<number | null>(null);
  categoryKey = signal('');
  stage = signal('');
  asOfDate = signal('');
  valueBridgeBasis = signal<ValueBridgeBasis>('all_years');
  showBenefits = signal(false);
  showActuals = signal(false);
  exportingBoardPack = signal(false);
  financialMode = computed(() => resolveFinancialMode(this.response()?.financial_mode, this.response(), this.configuration()));
  actualsAvailable = computed(() => financialModeUsesActuals(this.financialMode()) || (this.response()?.periods || []).some(row => this.parseMoney(row.benefits_actual) !== 0 || this.parseMoney(row.total_costs_actual) !== 0 || this.parseMoney(row.net_value_actual) !== 0));

  readonly granularities: { id: Granularity; label: string }[] = [
    { id: 'monthly', label: 'Monthly' },
    { id: 'quarterly', label: 'Quarterly' },
    { id: 'yearly', label: 'Yearly' },
  ];
  readonly valueBridgeBasisOptions: { id: ValueBridgeBasis; label: string }[] = [
    { id: 'all_years', label: 'All years' },
    { id: 'in_year', label: 'In-year' },
    { id: 'target_year_run_rate', label: 'Target-year run-rate' },
    { id: 'cumulative', label: 'Cumulative through year' },
  ];

  costCategories = computed(() => (this.configuration()?.cost_categories || [])
    .filter(item => item.is_active));
  stageOptions = computed(() => {
    const seen = new Set<string>();
    const options: Array<{ id: string; label: string }> = [];
    for (const gate of this.stageGateDefinitions().filter(item => item.is_active !== false)) {
      for (const [id, label] of [[gate.from_stage, this.stageLabel(gate.from_stage)], [gate.to_stage, this.stageLabel(gate.to_stage)]]) {
        if (!id || seen.has(id)) continue;
        options.push({ id, label });
        seen.add(id);
      }
    }
    return options;
  });

  visibleSummaryCards = computed(() => {
    const summary = this.response()?.summary || [];
    if (this.showBenefits()) return summary;
    return summary.filter(card => !['benefits', 'net_value'].includes(card.key));
  });
  targetSummary = computed(() => this.response()?.target_summary || null);

  effectiveYear(): number | null {
    return this.year() ?? this.response()?.selected_year ?? null;
  }

  ngOnInit(): void {
    this.api.get<FinancialConfiguration>('/financial-engine-configuration').subscribe({
      next: config => {
        this.configuration.set(config);
        const currency = this.normalizeCurrency(config.settings?.reporting_currency);
        if (currency) this.reportingCurrency.set(currency);
      },
      error: () => this.configuration.set({ cost_categories: [] }),
    });
    this.api.get<StageGateDefinition[]>('/governance/stage-gates').subscribe({
      next: gates => this.stageGateDefinitions.set(Array.isArray(gates) ? gates : []),
      error: () => this.stageGateDefinitions.set([]),
    });
    this.api.get<TenantAnnualBaselineResponse>('/financial-engine/annual-baselines').subscribe({
      next: res => this.tenantAnnualBaselines.set(Array.isArray(res.values) ? res.values : []),
      error: () => this.tenantAnnualBaselines.set([]),
    });
    this.load();
  }

  setGranularity(value: Granularity): void {
    this.granularity.set(value);
    this.closeDrawer();
    this.load();
  }

  setYear(value: string | number | null): void {
    const year = Number(value);
    this.year.set(Number.isFinite(year) && year > 0 ? year : null);
    this.closeDrawer();
    this.load();
  }

  setCategory(value: string): void {
    this.categoryKey.set(value || '');
    this.closeDrawer();
    this.load();
  }

  setStage(value: string): void {
    this.stage.set(value || '');
    this.closeDrawer();
    this.load();
  }

  setAsOfDate(value: string): void {
    this.asOfDate.set(value || '');
    this.loadValueRamp();
  }

  setValueBridgeBasis(value: ValueBridgeBasis): void {
    this.valueBridgeBasis.set(value || 'all_years');
    this.loadValueBridge();
  }

  load(): void {
    this.portfolioRequest?.unsubscribe();
    this.valueRampRequest?.unsubscribe();
    this.valueBridgeRequest?.unsubscribe();
    this.valueRamp.set(null);
    this.valueBridge.set(null);
    this.loading.set(true);
    this.loadError.set(null);
    const params = new URLSearchParams({ granularity: this.granularity() });
    if (this.year()) params.set('year', String(this.year()));
    if (this.categoryKey()) params.set('category_key', this.categoryKey());
    if (this.stage()) params.set('stage', this.stage());
    this.portfolioRequest = this.api.get<PortfolioFinancialsResponse>(`/portfolio/financials?${params.toString()}`)
      .subscribe({
        next: res => {
          const currency = this.normalizeCurrency(res.reporting_currency);
          if (!currency) {
            this.showLoadError('Tenant reporting currency is unavailable. Correct the tenant financial settings before using portfolio financials.');
            return;
          }
          this.response.set(res);
          this.reportingCurrency.set(currency);
          this.loading.set(false);
          if (this.year() === null && res.selected_year) {
            this.year.set(res.selected_year);
          }
          this.loadValueRamp();
          this.loadValueBridge();
        },
        error: () => {
          this.showLoadError('Current portfolio financials could not be loaded. Retry before using or presenting financial figures.');
        },
      });
  }

  loadValueRamp(): void {
    this.valueRampRequest?.unsubscribe();
    this.valueRamp.set(null);
    this.valueRampError.set(null);
    const params = new URLSearchParams({ granularity: this.granularity() });
    if (this.year()) params.set('run_rate_year', String(this.year()));
    if (this.categoryKey()) params.set('category_key', this.categoryKey());
    if (this.stage()) params.set('stage', this.stage());
    if (this.asOfDate()) params.set('as_of_date', this.asOfDate());
    this.valueRampRequest = this.api.get<ValueRampResponse>(`/portfolio/value-ramp?${params.toString()}`)
      .subscribe({
        next: res => this.valueRamp.set(res),
        error: () => this.valueRampError.set('Value ramp could not be loaded. Retry before using these figures.'),
      });
  }

  loadValueBridge(): void {
    this.valueBridgeRequest?.unsubscribe();
    this.valueBridge.set(null);
    this.valueBridgeError.set(null);
    const params = new URLSearchParams({ basis: this.valueBridgeBasis() });
    if (this.year()) params.set('year', String(this.year()));
    this.valueBridgeRequest = this.api.get<ValueBridgeResponse>(`/portfolio/value-bridge?${params.toString()}`)
      .subscribe({
        next: res => this.valueBridge.set(res),
        error: () => this.valueBridgeError.set('Value bridge could not be loaded. Retry before using these figures.'),
      });
  }

  openPeriod(row: PeriodRow): void {
    this.contributorsRequest?.unsubscribe();
    this.contributorsError.set(null);
    this.selectedPeriod.set(row);
    this.contributors.set(null);
    this.contributorsLoading.set(true);
    const params = new URLSearchParams({
      granularity: this.granularity(),
      period: row.period,
      year: String(row.year),
    });
    if (this.categoryKey()) params.set('category_key', this.categoryKey());
    if (this.stage()) params.set('stage', this.stage());
    this.contributorsRequest = this.api.get<ContributorsResponse>(`/portfolio/financials/contributors?${params.toString()}`)
      .subscribe({
        next: res => {
          this.contributors.set(res);
          this.contributorsLoading.set(false);
        },
        error: () => {
          this.contributors.set(null);
          this.contributorsError.set('Contributors could not be loaded. Retry to see the source initiatives.');
          this.contributorsLoading.set(false);
        },
      });
  }

  openTrendPeriod(row: { period: string }): void {
    const period = (this.response()?.periods || []).find(item => item.period === row.period);
    if (period) this.openPeriod(period);
  }

  closeDrawer(): void {
    this.contributorsRequest?.unsubscribe();
    this.contributorsError.set(null);
    this.selectedPeriod.set(null);
    this.contributors.set(null);
    this.contributorsLoading.set(false);
  }

  formatMoney(value: string | number | null | undefined): string {
    const parsed = this.parseMoney(value);
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: this.reportingCurrency(),
      maximumFractionDigits: 0,
    }).format(parsed);
  }

  formatPercentage(value: string | number | null | undefined): string {
    if (value === null || value === undefined || value === '') return 'n/a';
    return new Intl.NumberFormat('en-US', {
      style: 'percent',
      maximumFractionDigits: 1,
    }).format(this.parseMoney(value) / 100);
  }

  private normalizeCurrency(value: string | null | undefined): string | null {
    const currency = String(value || '').trim().toUpperCase();
    return /^[A-Z]{3}$/.test(currency) ? currency : null;
  }

  private showLoadError(message: string): void {
    this.response.set(null);
    this.valueRamp.set(null);
    this.valueBridge.set(null);
    this.loading.set(false);
    this.loadError.set(message);
  }

  parseMoney(value: string | number | null | undefined): number {
    if (value === null || value === undefined) return 0;
    const parsed = typeof value === 'string' ? Number(value) : value;
    return Number.isFinite(parsed) ? parsed : 0;
  }

  validationStatusLabel(value?: BenefitValidationStatus): string {
    if (value === 'finance_validated') return 'Finance validated';
    if (value === 'submitted') return 'Submitted to Finance';
    if (value === 'rejected') return 'Rejected';
    return 'Draft';
  }

  exportBoardPack(): void {
    this.boardPackError.set(null);
    this.exportingBoardPack.set(true);
    const params = new URLSearchParams({ basis: this.valueBridgeBasis() });
    if (this.year()) params.set('year', String(this.year()));
    this.api.getBlob(`/portfolio/board-pack.xlsx?${params.toString()}`).subscribe({
      next: blob => {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = 'transmuter-board-pack.xlsx';
        anchor.click();
        URL.revokeObjectURL(url);
        this.exportingBoardPack.set(false);
      },
      error: () => {
        this.exportingBoardPack.set(false);
        this.boardPackError.set('Board pack export failed. Retry the export to download a current workbook.');
      },
    });
  }

  portfolioBaselineYear(): number | null {
    const years = this.baselineCandidateYears();
    if (!years.length) return null;
    const selectedYear = this.year();
    const eligibleYears = selectedYear ? years.filter(year => year <= selectedYear) : years;
    return Math.max(...(eligibleYears.length ? eligibleYears : years));
  }

  annualRevenueBaseline(): string | null {
    return this.baselineValue('annual_revenue_baseline');
  }

  annualGrossMarginBaseline(): string | null {
    return this.baselineValue('annual_gross_margin_baseline');
  }

  hasPortfolioBaseline(): boolean {
    return this.parseMoney(this.annualRevenueBaseline()) > 0 || this.parseMoney(this.annualGrossMarginBaseline()) > 0;
  }

  baselineGrossMarginRateLabel(): string {
    const revenue = this.parseMoney(this.annualRevenueBaseline());
    const margin = this.parseMoney(this.annualGrossMarginBaseline());
    if (revenue <= 0 || margin <= 0) return 'n/a';
    return new Intl.NumberFormat('en-US', {
      style: 'percent',
      maximumFractionDigits: 1,
    }).format(margin / revenue);
  }

  grossMarginBaselinePerPeriod(): number | null {
    const margin = this.parseMoney(this.annualGrossMarginBaseline());
    if (margin <= 0) return null;
    if (this.granularity() === 'monthly') return margin / 12;
    if (this.granularity() === 'quarterly') return margin / 4;
    return margin;
  }

  trendBaselineLabel(): string {
    const year = this.portfolioBaselineYear();
    return year ? `FY${year} GM baseline` : 'GM baseline';
  }

  selectedStageLabel(): string {
    const stage = this.stage();
    if (!stage) return 'All stages';
    return this.stageOptions().find(option => option.id === stage)?.label || this.stageLabel(stage);
  }

  private stageLabel(value: string): string {
    return value.replace(/_/g, ' ').replace(/\b\w/g, char => char.toUpperCase());
  }

  private baselineCandidateYears(): number[] {
    const years = new Set<number>();
    for (const row of this.tenantAnnualBaselines()) {
      if (!['annual_revenue_baseline', 'annual_gross_margin_baseline'].includes(row.metric_key || '')) continue;
      const year = Number(row.baseline_year);
      if (Number.isFinite(year)) years.add(year);
    }
    return Array.from(years).sort((a, b) => a - b);
  }

  private baselineValue(metricKey: 'annual_revenue_baseline' | 'annual_gross_margin_baseline'): string | null {
    const year = this.portfolioBaselineYear();
    if (!year) return null;
    return this.tenantAnnualBaselines()
      .find(row => row.metric_key === metricKey && Number(row.baseline_year) === year)
      ?.value || null;
  }
}
