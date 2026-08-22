import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../../core/services/api.service';
import { AuthService } from '../../../core/services/auth.service';
import { CompactFilterToolbarComponent, type CompactFilterGroup } from '../../../shared/components/compact-filter-toolbar/compact-filter-toolbar.component';

interface InitiativeItem {
  id: string;
  initiative_code: string;
  name: string;
  business_unit_ids: string[];
  business_units: Array<{ id: string; name: string }>;
  workstream_id: string | null;
  workstream_name: string | null;
  owner_name: string | null;
  type: string | null;
  priority: string;
  rag_status: string;
  stage: string;
  country: string | null;
  tag: string | null;
  pressure_score: string | null;
  planned_value_base: string | null;
  planned_value_high: string | null;
  archived_at: string | null;
}

type PipelineMultiFilterKey = 'business_unit_id' | 'workstream_id' | 'priority' | 'tag';

interface FilterOption {
  id: string;
  name: string;
}

interface StageGateDefinition {
  gate_number: number;
  label: string;
  from_stage: string;
  to_stage: string;
  is_active: boolean;
}

const FALLBACK_STAGES: FilterOption[] = [
  { id: 'scoping', name: 'Scoping' },
  { id: 'in_progress', name: 'In-Progress' },
  { id: 'complete', name: 'Complete' },
];
const FILTER_STATE_KEY = 'transmuter.filters.initiatives.pipeline';
const PIPELINE_SORT_FIELDS = new Set([
  'initiative_code', 'name', 'priority', 'rag_status', 'stage',
  'planned_start', 'planned_end', 'created_at', 'updated_at',
]);

@Component({
  selector: 'app-pipeline',
  standalone: true,
  imports: [RouterLink, FormsModule, CompactFilterToolbarComponent],
  styles: [`
    :host { display: block; }

    @keyframes shimmer {
      0%   { background-position: -800px 0; }
      100% { background-position:  800px 0; }
    }
    .skeleton {
      background: linear-gradient(
        90deg,
        var(--t-surface-raised) 25%,
        var(--t-border)         50%,
        var(--t-surface-raised) 75%
      );
      background-size: 800px 100%;
      animation: shimmer 1.4s infinite linear;
      border-radius: 4px;
    }

    @keyframes fadeUp {
      from { opacity: 0; transform: translateY(5px); }
      to   { opacity: 1; transform: translateY(0); }
    }
    .row-enter { animation: fadeUp 0.25s ease both; }

    .rag-dot-red { box-shadow: 0 0 0 3px rgba(239,68,68,0.2); }

    .priority-high { color: #991b1b; background: rgba(239,68,68,.12); border-color: rgba(153,27,27,.35); }
    .priority-medium { color: #92400e; background: rgba(245,158,11,.12); border-color: rgba(146,64,14,.35); }
    .priority-low { color: #374151; background: rgba(107,114,128,.12); border-color: rgba(55,65,81,.35); }
    :host-context(.dark) .priority-high { color: #fca5a5; }
    :host-context(.dark) .priority-medium { color: #fcd34d; }
    :host-context(.dark) .priority-low { color: #d1d5db; }

    .filter-panel {
      min-width: 150px;
      border: 1px solid var(--t-border);
      background: var(--t-surface-raised);
      padding: 8px;
    }
    .filter-label {
      margin-bottom: 6px;
      color: var(--t-text-tertiary);
      font-size: 10px;
      font-weight: 900;
      letter-spacing: 0.12em;
      text-transform: uppercase;
    }
    .filter-options {
      display: grid;
      gap: 4px;
      max-height: 76px;
      overflow-y: auto;
    }
    .filter-option {
      display: flex;
      align-items: center;
      gap: 6px;
      min-height: 24px;
      border: 1px solid var(--t-border);
      background: var(--t-surface);
      padding: 3px 6px;
      color: var(--t-text-secondary);
      font-size: 11px;
      font-weight: 700;
    }
    .filter-option input {
      accent-color: var(--t-accent);
    }
    .filter-option:has(input:checked) {
      border-color: var(--t-accent);
      background: var(--t-accent-soft);
      color: var(--t-text-primary);
    }

    .expand-area {
      display: grid;
      grid-template-rows: 0fr;
      transition: grid-template-rows 0.2s ease;
    }
    .expand-area.open { grid-template-rows: 1fr; }
    .expand-inner { overflow: hidden; }

    select {
      appearance: none;
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%236b7280' stroke-width='1.5' fill='none' stroke-linecap='round'/%3E%3C/svg%3E");
      background-repeat: no-repeat;
      background-position: right 8px center;
      padding-right: 26px !important;
    }
  `],
  template: `
<div class="min-h-screen" style="background:var(--t-bg)">

  <!-- PAGE HEADER -->
  <div class="px-8 pt-8 pb-5 border-b" style="border-color:var(--t-border)">
    <div class="flex items-start justify-between mb-5">
      <div>
        <h1 class="text-3xl font-bold tracking-tight" style="color:var(--t-text-primary)">
          Initiatives<span style="color:var(--t-accent)">.</span>
        </h1>
        <p class="text-sm mt-0.5" style="color:var(--t-text-secondary)">
          @if (loading()) { Loading portfolio&hellip; }
          @else {
            {{ total() }} initiative{{ total() === 1 ? '' : 's' }}
            across {{ activeStageCount() }} stage{{ activeStageCount() === 1 ? '' : 's' }}
          }
        </p>
      </div>

      <div class="flex items-center gap-3 pt-1">
        <!-- View toggle -->
        <div class="flex rounded-lg p-0.5 border text-xs"
             style="background:var(--t-surface-raised);border-color:var(--t-border)">
          <span class="px-3 py-1.5 rounded-md font-medium shadow-sm"
                style="background:var(--t-surface);color:var(--t-text-primary)">Pipeline</span>
          <a routerLink="/initiatives/matrix"
             class="px-3 py-1.5 rounded-md transition-colors duration-150"
             style="color:var(--t-text-secondary)">Matrix</a>
        </div>
        <button
          type="button"
          class="text-xs transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50"
          style="color:var(--t-text-secondary)"
          [disabled]="exportingCsv()"
          (click)="exportCsv()"
          aria-label="Export initiatives CSV">
          {{ exportingCsv() ? 'Exporting CSV…' : 'Export CSV ↗' }}
        </button>
        @if (canManageInitiatives()) {
          <button class="btn-primary text-sm flex items-center gap-2"
                  (click)="openNewInitiative()"
                  aria-label="Create new initiative">
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
              <path d="M6 1v10M1 6h10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
            </svg>
            New Initiative
          </button>
        }
      </div>
    </div>

    <app-compact-filter-toolbar
      [searchValue]="searchValue"
      searchPlaceholder="Search initiatives..."
      [groups]="filterGroups()"
      [hasFilters]="hasFilters()"
      clearTestId="initiatives-clear-filters"
      (searchValueChange)="onSearchChange($event)"
      (groupSelectionChange)="onFilterGroupChange($event)"
      (clearFilters)="clearFilters()" />

    <div class="mt-4 flex flex-wrap items-end gap-3 border border-[var(--t-border)] bg-[var(--t-surface-raised)] p-3">
      <label class="grid gap-1 text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Sort by
        <select class="input-field py-2 text-xs" [(ngModel)]="sortBy" (ngModelChange)="onListControlsChange()" aria-label="Sort initiatives">
          <option value="initiative_code">Initiative code</option><option value="name">Name</option><option value="priority">Priority</option><option value="rag_status">RAG status</option><option value="stage">Stage</option><option value="planned_start">Planned start</option><option value="updated_at">Last updated</option>
        </select>
      </label>
      <label class="grid gap-1 text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Direction
        <select class="input-field py-2 text-xs" [(ngModel)]="sortDirection" (ngModelChange)="onListControlsChange()" aria-label="Sort direction"><option value="asc">Ascending</option><option value="desc">Descending</option></select>
      </label>
      <label class="grid gap-1 text-[10px] font-black uppercase tracking-widest text-[var(--t-text-tertiary)]">Rows
        <select class="input-field py-2 text-xs" [(ngModel)]="pageSize" (ngModelChange)="onListControlsChange()" aria-label="Initiatives per page"><option [ngValue]="25">25</option><option [ngValue]="50">50</option><option [ngValue]="100">100</option><option [ngValue]="200">200</option></select>
      </label>
      <label class="flex items-center gap-2 pb-2 text-xs font-bold text-[var(--t-text-primary)]"><input type="checkbox" [(ngModel)]="includeArchived" (ngModelChange)="onListControlsChange()" aria-label="Include archived initiatives">Include archived</label>
    </div>
    @if (exportError()) {
      <p class="mt-3 border border-[var(--t-red)] bg-[var(--t-surface-raised)] p-3 text-sm font-bold text-[var(--t-red)]" role="alert">
        {{ exportError() }}
      </p>
    }
    @if (loadError()) {
      <div class="mt-3 border border-[var(--t-red)] bg-[var(--t-surface-raised)] p-4" role="alert">
        <p class="text-sm font-bold text-[var(--t-red)]">{{ loadError() }}</p>
        <button type="button" class="btn-secondary mt-3 text-xs" (click)="reload(false)" [disabled]="loading()">Try again</button>
      </div>
    }
    <p class="sr-only" aria-live="polite">{{ statusAnnouncement() }}</p>
  </div>

  <!-- PIPELINE -->
  <div class="px-8 py-6">

    <!-- Loading skeletons -->
    @if (loading()) {
      <div class="space-y-1">
        @for (n of skeletons; track n) {
          <div class="flex items-center gap-4 px-4 rounded-lg border"
               style="padding-top:14px;padding-bottom:14px;background:var(--t-surface);border-color:var(--t-border)">
            <div class="skeleton rounded-full flex-shrink-0" style="width:8px;height:8px"></div>
            <div class="skeleton flex-shrink-0" style="height:12px;width:200px"></div>
            <div class="skeleton rounded-full flex-shrink-0" style="height:18px;width:48px"></div>
            <div class="skeleton rounded-md flex-shrink-0" style="height:18px;width:88px"></div>
            <div class="flex-1"></div>
            <div class="skeleton" style="height:12px;width:60px"></div>
            <div class="skeleton rounded-full" style="height:22px;width:28px"></div>
          </div>
        }
      </div>
    }

    <!-- Empty state -->
    @if (!loading() && total() === 0) {
      <div class="flex flex-col items-center justify-center py-28 text-center">
        <div class="rounded-2xl border flex items-center justify-center mb-5"
             style="width:64px;height:64px;background:var(--t-surface-raised);border-color:var(--t-border)">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none"
               stroke="var(--t-text-secondary)" stroke-width="1.5">
            <rect x="3" y="3" width="18" height="18" rx="2"/>
            <path d="M3 9h18M9 21V9"/>
          </svg>
        </div>
        <h3 class="text-base font-semibold mb-1" style="color:var(--t-text-primary)">
          @if (hasFilters()) { No initiatives match these filters }
          @else { Portfolio is empty }
        </h3>
        <p class="text-sm mb-6 max-w-xs" style="color:var(--t-text-secondary)">
          @if (hasFilters()) { Try adjusting your filters to see more results. }
          @else if (canManageInitiatives()) { Start by creating your first transformation initiative. }
          @else { No initiatives are currently available for your role. }
        </p>
        @if (hasFilters()) {
          <button (click)="clearFilters()" class="btn-secondary text-sm">Clear filters</button>
        } @else if (canManageInitiatives()) {
          <button class="btn-primary text-sm flex items-center gap-2"
                  (click)="openNewInitiative()"
                  aria-label="Create new initiative">
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
              <path d="M6 1v10M1 6h10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
            </svg>
            New Initiative
          </button>
        } @else {
          <a routerLink="/dashboard" class="btn-secondary text-sm">Back to dashboard</a>
        }
      </div>
    }

    <!-- Stage groups -->
    @if (!loading() && total() > 0) {
      <div class="space-y-4">
        @for (stage of stageOptions(); track stage.id) {
          @let stageItems = grouped()[stage.id];
          @if (stageItems.length > 0) {
            <div
              class="rounded-xl overflow-hidden border"
              style="border-color:var(--t-border)"
              data-testid="pipeline-stage-group"
              [attr.data-stage-id]="stage.id">

              <!-- Stage header -->
              <div class="flex items-center justify-between px-4 py-2.5 border-b"
                   style="background:var(--t-surface-raised);border-color:var(--t-border)">
                <div class="flex items-center gap-3">
                  <div class="rounded-full flex-shrink-0"
                       style="width:3px;height:16px;background:var(--t-accent)"></div>
                  <span class="text-xs font-bold uppercase tracking-widest"
                        style="color:var(--t-text-primary);letter-spacing:.12em">
                    {{ stage.name }}
                  </span>
                  <span class="text-xs rounded-full px-2 py-0.5 font-medium"
                        style="background:var(--t-border);color:var(--t-text-primary)">
                    {{ stageItems.length }}
                  </span>
                </div>
                <span class="text-xs font-mono" style="color:var(--t-text-secondary)">
                  {{ stageTotalValue(stage.id) }}
                </span>
              </div>

              <!-- Column labels -->
              <div class="px-4 py-2 border-b"
                   style="background:var(--t-surface);border-color:var(--t-border);
                          display:grid;
                          grid-template-columns:12px 1fr 72px 112px 88px 28px 16px;
                          gap:16px;align-items:center">
                <span></span>
                <span class="text-[10px] font-semibold uppercase"
                      style="color:var(--t-text-secondary);letter-spacing:.1em">Initiative</span>
                <span class="text-[10px] font-semibold uppercase text-center"
                      style="color:var(--t-text-secondary)">Priority</span>
                <span class="text-[10px] font-semibold uppercase"
                      style="color:var(--t-text-secondary)">Workstream</span>
                <span class="text-[10px] font-semibold uppercase text-right"
                      style="color:var(--t-text-secondary)">Value</span>
                <span class="text-[10px] font-semibold uppercase text-center"
                      title="Pressure Score" style="color:var(--t-text-secondary)">P</span>
                <span></span>
              </div>

              <!-- Rows -->
              @for (item of stageItems; track item.id; let idx = $index) {
                <div class="border-b last:border-b-0" style="border-color:var(--t-border)">

                  <!-- Main row -->
                  <div class="row-enter px-4 items-center cursor-pointer"
                       [style.animation-delay]="(idx * 35) + 'ms'"
                       [style.background]="isExpanded(item.id) ? 'var(--t-surface-raised)' : 'var(--t-surface)'"
                       style="display:grid;
                              grid-template-columns:12px 1fr 72px 112px 88px 28px 16px;
                              gap:16px;padding-top:14px;padding-bottom:14px;
                              transition:background 0.15s ease"
                       (click)="toggleRow(item.id)"
                       (keydown.enter)="toggleRow(item.id)"
                       (keydown.space)="$event.preventDefault(); toggleRow(item.id)"
                       role="button"
                       tabindex="0"
                       [attr.aria-expanded]="isExpanded(item.id)"
                       [attr.aria-label]="(isExpanded(item.id) ? 'Collapse ' : 'Expand ') + item.initiative_code + ' ' + item.name"
                       (mouseover)="$event.currentTarget && setRowHover($event, true)"
                       (mouseout)="$event.currentTarget && setRowHover($event, false)">

                    <!-- RAG dot -->
                    <div class="rounded-full flex-shrink-0"
                         [class.rag-dot-red]="item.rag_status === 'red'"
                         [style.background]="ragColor(item.rag_status)"
                         style="width:8px;height:8px;justify-self:center"></div>

                    <!-- Code + Name -->
                    <div class="min-w-0 flex items-center gap-2">
                      <span class="text-[9px] font-mono flex-shrink-0 px-1.5 py-0.5 rounded bg-[var(--t-surface-raised)] border border-[var(--t-border)]"
                            style="color:var(--t-text-secondary)">
                        {{ item.initiative_code }}
                      </span>
                      <span class="text-sm font-bold truncate group-hover:text-[var(--t-accent)] transition-colors"
                         style="color:var(--t-text-primary)">
                        {{ item.name }}
                      </span>
                    </div>

                    <!-- Priority -->
                    <div class="flex justify-center">
                      <span class="text-[9px] font-black uppercase tracking-widest px-2.5 py-1 rounded-lg shadow-sm border"
                            [class.priority-high]="item.priority === 'high'"
                            [class.priority-medium]="item.priority === 'medium'"
                            [class.priority-low]="item.priority !== 'high' && item.priority !== 'medium'">
                        {{ item.priority }}
                      </span>
                    </div>

                    <!-- Workstream -->
                    <div>
                      @if (item.workstream_name) {
                        <span class="text-[10px] font-bold uppercase tracking-tighter px-2 py-1 rounded-xl block truncate border text-center shadow-sm"
                              style="color:var(--t-text-primary);background:var(--t-surface-raised);border-color:var(--t-border)">
                          {{ item.workstream_name }}
                        </span>
                      } @else {
                        <span class="text-xs block text-center opacity-30" style="color:var(--t-text-secondary)">—</span>
                      }
                    </div>

                    <!-- Value -->
                    <div class="text-right">
                      <span class="text-sm font-black text-[var(--t-text-primary)]">
                        {{ formatValue(item.planned_value_base) }}
                      </span>
                    </div>

                    <!-- Pressure -->
                    <div class="flex justify-center">
                      @if (item.pressure_score) {
                        <span class="text-xs font-black px-2 py-0.5 rounded bg-[var(--t-surface-raised)]"
                              [style.color]="pressureColor(item.pressure_score)">
                          {{ (+item.pressure_score).toFixed(1) }}
                        </span>
                      } @else {
                        <span class="text-xs opacity-30" style="color:var(--t-text-secondary)">—</span>
                      }
                    </div>

                    <!-- Chevron -->
                    <div class="flex justify-center">
                      <svg [style.transform]="isExpanded(item.id) ? 'rotate(90deg)' : ''"
                           style="transition:transform 0.2s ease"
                           width="12" height="12" viewBox="0 0 12 12" fill="none">
                        <path d="M4.5 2.5L8 6l-3.5 3.5"
                              stroke="var(--t-text-secondary)" stroke-width="1.5"
                              stroke-linecap="round" stroke-linejoin="round"/>
                      </svg>
                    </div>
                  </div>

                  <!-- Inline expand -->
                  <div class="expand-area" [class.open]="isExpanded(item.id)">
                    <div class="expand-inner">
                      <div class="px-12 py-4 grid gap-6 border-t text-xs"
                           style="grid-template-columns:repeat(5,1fr);background:var(--t-bg);border-color:var(--t-border)">
                        <div>
                          <p class="font-semibold uppercase mb-1.5"
                             style="font-size:9px;letter-spacing:.1em;color:var(--t-text-secondary)">RAG</p>
                          <div class="flex items-center gap-1.5">
                            <div class="rounded-full" style="width:6px;height:6px"
                                 [style.background]="ragColor(item.rag_status)"></div>
                            <span class="font-medium capitalize" style="color:var(--t-text-primary)">
                              {{ item.rag_status }}
                            </span>
                          </div>
                        </div>
                        <div>
                          <p class="font-semibold uppercase mb-1.5"
                             style="font-size:9px;letter-spacing:.1em;color:var(--t-text-secondary)">Type</p>
                          <span style="color:var(--t-text-primary)">{{ formatType(item.type) }}</span>
                        </div>
                        <div>
                          <p class="font-semibold uppercase mb-1.5"
                             style="font-size:9px;letter-spacing:.1em;color:var(--t-text-secondary)">Country</p>
                          <span style="color:var(--t-text-primary)">{{ item.country || '—' }}</span>
                        </div>
                        <div>
                          <p class="font-semibold uppercase mb-1.5"
                             style="font-size:9px;letter-spacing:.1em;color:var(--t-text-secondary)">Owner</p>
                          <span style="color:var(--t-text-primary)">{{ item.owner_name || '—' }}</span>
                        </div>
                        <div class="flex items-start pt-3">
                          <a [routerLink]="['/initiatives', item.id]"
                             (click)="$event.stopPropagation()"
                             (keydown)="$event.stopPropagation()"
                             class="text-xs font-semibold flex items-center gap-1"
                             style="color:var(--t-accent)">
                            View detail
                            <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                              <path d="M2 5h6M5 2l3 3-3 3" stroke="currentColor"
                                    stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                            </svg>
                          </a>
                          @if (canManageInitiatives()) {
                            <button type="button" class="btn-ghost ml-3 text-[10px]" [disabled]="archiveBusy().has(item.id)" (click)="$event.stopPropagation(); toggleArchive(item)" (keydown)="$event.stopPropagation()" [attr.aria-label]="(item.archived_at ? 'Restore ' : 'Archive ') + item.name">{{ archiveBusy().has(item.id) ? 'Working…' : (item.archived_at ? 'Restore' : 'Archive') }}</button>
                          }
                        </div>
                      </div>
                    </div>
                  </div>

                </div>
              }
            </div>
          }
        }
      </div>
      <nav class="mt-6 flex items-center justify-between border-t border-[var(--t-border)] pt-4" aria-label="Initiative pagination">
        <p class="text-xs font-bold text-[var(--t-text-secondary)]">Page {{ page }} of {{ totalPages() }} · {{ total() }} initiatives</p>
        <div class="flex gap-2"><button type="button" class="btn-secondary text-xs" (click)="goToPage(page - 1)" [disabled]="page <= 1" aria-label="Previous initiative page">Previous</button><button type="button" class="btn-secondary text-xs" (click)="goToPage(page + 1)" [disabled]="page >= totalPages()" aria-label="Next initiative page">Next</button></div>
      </nav>
    }
  </div>

</div>
  `,
})
export class PipelineComponent {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);

  readonly loading = signal(true);
  readonly exportingCsv = signal(false);
  readonly exportError = signal<string | null>(null);
  readonly loadError = signal<string | null>(null);
  readonly statusAnnouncement = signal('');
  readonly archiveBusy = signal(new Set<string>());
  readonly total = signal(0);
  readonly initiatives = signal<InitiativeItem[]>([]);
  readonly expandedRows = signal(new Set<string>());
  readonly availableFilters = signal<{
    business_units: FilterOption[];
    workstreams: FilterOption[];
    priorities: FilterOption[];
    tags: FilterOption[];
  }>({
    business_units: [],
    workstreams: [],
    priorities: [],
    tags: [],
  });

  searchValue = '';
  ragFilter = '';
  businessUnitFilter: string[] = [];
  workstreamFilter: string[] = [];
  stageFilter = '';
  priorityFilter: string[] = [];
  tagFilter: string[] = [];
  stageDefinitions = signal<StageGateDefinition[]>([]);

  readonly skeletons = Array.from({ length: 7 }, (_, i) => i);
  readonly stageOptions = computed(() => {
    const configured = this.configuredStageOptions();
    const configuredIds = new Set(configured.map(option => option.id));
    const initiativeStages = Array.from(new Set(this.initiatives().map(item => item.stage).filter(Boolean)));
    const extras = initiativeStages
      .filter(stage => !configuredIds.has(stage))
      .map(stage => ({ id: stage, name: this.labelize(stage) }));
    const options = configured.length ? configured : FALLBACK_STAGES;
    return [...options, ...extras];
  });

  readonly grouped = computed(() => {
    const items = this.initiatives();
    return Object.fromEntries(
      this.stageOptions().map(s => [s.id, items.filter(i => i.stage === s.id)])
    ) as Record<string, InitiativeItem[]>;
  });

  readonly activeStageCount = computed(() =>
    this.stageOptions().filter(s => (this.grouped()[s.id]?.length ?? 0) > 0).length
  );

  private readonly router = inject(Router);

  private searchTimer: ReturnType<typeof setTimeout> | null = null;
  page = 1;
  pageSize = 25;
  sortBy = 'initiative_code';
  sortDirection: 'asc' | 'desc' = 'asc';
  includeArchived = false;
  readonly totalPages = computed(() => Math.max(1, Math.ceil(this.total() / this.pageSize)));

  constructor() {
    this.loadFilterOptions();
    this.route.queryParamMap.subscribe(params => {
      const requestedPage = Number(params.get('page') || 1);
      this.page = Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
      this.pageSize = [25, 50, 100, 200].includes(Number(params.get('page_size'))) ? Number(params.get('page_size')) : 25;
      const requestedSort = params.get('sort_by') || 'initiative_code';
      this.sortBy = PIPELINE_SORT_FIELDS.has(requestedSort) ? requestedSort : 'initiative_code';
      this.sortDirection = params.get('sort_desc') === 'true' ? 'desc' : 'asc';
      this.includeArchived = params.get('include_archived') === 'true';
      const hasQueryFilters = this.hasQueryFilters(params);
      if (hasQueryFilters) {
        this.searchValue = params.get('search') ?? '';
        this.ragFilter = params.get('rag_status') ?? '';
        this.businessUnitFilter = this.parseFilterParam(params.get('business_unit_id'));
        this.workstreamFilter = this.parseFilterParam(params.get('workstream_id'));
        this.stageFilter = params.get('stage') ?? '';
        this.priorityFilter = this.parseFilterParam(params.get('priority'));
        this.tagFilter = this.parseFilterParam(params.get('tag'));
      } else {
        this.restoreFilters();
      }
      this.reload(false);
    });
  }

  openNewInitiative(): void {
    if (!this.canManageInitiatives()) return;
    this.router.navigate(['/initiatives/new']);
  }

  canManageInitiatives(): boolean {
    return this.auth.hasPermission('initiatives.manage_all');
  }

  exportCsv(): void {
    if (this.exportingCsv()) return;
    this.exportingCsv.set(true);
    this.exportError.set(null);
    this.api.getBlob('/initiatives/export').subscribe({
      next: blob => {
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'transmuter-initiatives.csv';
        link.click();
        URL.revokeObjectURL(url);
        this.exportingCsv.set(false);
      },
      error: () => {
        this.exportError.set('Initiative CSV export failed. Try again.');
        this.exportingCsv.set(false);
      },
    });
  }

  reload(syncState = true): void {
    if (syncState) {
      this.persistFilters();
      return;
    }
    const params: Record<string, string | number | boolean> = {
      page: this.page,
      page_size: this.pageSize,
      sort_by: this.sortBy,
      sort_desc: this.sortDirection === 'desc',
      include_archived: this.includeArchived,
    };
    if (this.searchValue.trim()) params['search'] = this.searchValue.trim();
    if (this.ragFilter) params['rag_status'] = this.ragFilter;
    if (this.businessUnitFilter.length) params['business_unit_id'] = this.businessUnitFilter.join(',');
    if (this.workstreamFilter.length) params['workstream_id'] = this.workstreamFilter.join(',');
    if (this.stageFilter) params['stage'] = this.stageFilter;
    if (this.priorityFilter.length) params['priority'] = this.priorityFilter.join(',');
    if (this.tagFilter.length) params['tag'] = this.tagFilter.join(',');

    this.loading.set(true);
    this.loadError.set(null);
    this.api
      .get<{ items: InitiativeItem[]; total: number }>('/initiatives', params)
      .subscribe({
        next: r => {
          this.initiatives.set(r.items);
          this.total.set(r.total);
          this.loading.set(false);
          this.statusAnnouncement.set(`Loaded page ${this.page} of ${this.totalPages()}, ${r.total} initiatives total.`);
        },
        error: () => {
          this.loadError.set('Initiatives could not be loaded. Your filters and page selection have been preserved.');
          this.loading.set(false);
        },
      });
  }

  scheduleReload(): void {
    if (this.searchTimer) clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => this.reload(), 300);
  }

  onSearchChange(value: string): void {
    this.searchValue = value;
    this.page = 1;
    this.scheduleReload();
  }

  onListControlsChange(): void {
    this.page = 1;
    this.reload();
  }

  goToPage(page: number): void {
    if (page < 1 || page > this.totalPages() || page === this.page) return;
    this.page = page;
    this.reload();
  }

  toggleArchive(item: InitiativeItem): void {
    if (this.archiveBusy().has(item.id)) return;
    const action = item.archived_at ? 'restore' : 'archive';
    this.archiveBusy.update(ids => new Set(ids).add(item.id));
    this.loadError.set(null);
    this.api.post(`/initiatives/${item.id}/${action}`, {}).subscribe({
      next: () => {
        this.archiveBusy.update(ids => {
          const next = new Set(ids);
          next.delete(item.id);
          return next;
        });
        this.statusAnnouncement.set(`${item.name} ${action === 'archive' ? 'archived' : 'restored'}.`);
        this.reload(false);
      },
      error: () => {
        this.archiveBusy.update(ids => {
          const next = new Set(ids);
          next.delete(item.id);
          return next;
        });
        this.loadError.set(`${item.name} could not be ${action === 'archive' ? 'archived' : 'restored'}.`);
      },
    });
  }

  filterGroups(): CompactFilterGroup[] {
    return [
      {
        key: 'business_unit_id',
        label: 'Business Unit',
        options: this.availableFilters().business_units,
        selected: this.businessUnitFilter,
        testId: 'initiatives-filter-business-unit',
      },
      {
        key: 'workstream_id',
        label: 'Workstream',
        options: this.availableFilters().workstreams,
        selected: this.workstreamFilter,
        testId: 'initiatives-filter-workstream',
      },
      {
        key: 'stage',
        label: 'Stage',
        mode: 'single',
        options: this.stageOptions(),
        selected: this.stageFilter ? [this.stageFilter] : [],
      },
      {
        key: 'priority',
        label: 'Priority',
        options: this.availableFilters().priorities,
        selected: this.priorityFilter,
        testId: 'initiatives-filter-priority',
      },
      {
        key: 'tag',
        label: 'Tag',
        options: this.availableFilters().tags,
        selected: this.tagFilter,
        testId: 'initiatives-filter-tag',
      },
    ];
  }

  loadFilterOptions(): void {
    this.api.get<any>('/dashboard').subscribe({
      next: response => {
        const filters = response?.available_filters || {};
        this.availableFilters.set({
          business_units: filters.business_units || [],
          workstreams: filters.workstreams || [],
          priorities: filters.priorities || [
            { id: 'high', name: 'High' },
            { id: 'medium', name: 'Medium' },
            { id: 'low', name: 'Low' },
          ],
          tags: filters.tags || [],
        });
      },
      error: () => undefined,
    });
    this.api.get<StageGateDefinition[]>('/governance/stage-gates').subscribe({
      next: response => this.stageDefinitions.set((response || []).filter(stage => stage.is_active !== false)),
      error: () => undefined,
    });
  }

  isFilterSelected(key: PipelineMultiFilterKey, value: string): boolean {
    return this.filterValues(key).includes(value);
  }

  onFilterGroupChange(change: { key: string; selected: string[] }): void {
    this.page = 1;
    if (change.key === 'stage') {
      this.stageFilter = change.selected[0] || '';
      this.reload();
      return;
    }
    const key = change.key as PipelineMultiFilterKey;
    this.setFilterValues(key, change.selected);
    this.reload();
  }

  toggleFilter(key: PipelineMultiFilterKey, value: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    const current = this.filterValues(key);
    this.onFilterGroupChange({
      key,
      selected: checked
        ? Array.from(new Set([...current, value]))
        : current.filter(item => item !== value),
    });
  }

  hasFilters(): boolean {
    return !!(
      this.searchValue ||
      this.ragFilter ||
      this.businessUnitFilter.length ||
      this.workstreamFilter.length ||
      this.stageFilter ||
      this.priorityFilter.length ||
      this.tagFilter.length
    );
  }

  clearFilters(): void {
    this.searchValue = '';
    this.ragFilter = '';
    this.businessUnitFilter = [];
    this.workstreamFilter = [];
    this.stageFilter = '';
    this.priorityFilter = [];
    this.tagFilter = [];
    this.page = 1;
    this.reload();
  }

  private persistFilters(): void {
    const state = this.currentFilterState();
    localStorage.setItem(FILTER_STATE_KEY, JSON.stringify(state));
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: this.queryParamsFromState(state),
      replaceUrl: true,
    }).then(changed => {
      if (!changed) this.reload(false);
    });
  }

  private restoreFilters(): void {
    try {
      const raw = localStorage.getItem(FILTER_STATE_KEY);
      if (!raw) return;
      const state = JSON.parse(raw) as Record<string, string | string[]>;
      this.searchValue = typeof state['search'] === 'string' ? state['search'] : '';
      this.ragFilter = typeof state['rag_status'] === 'string' ? state['rag_status'] : '';
      this.businessUnitFilter = Array.isArray(state['business_unit_id']) ? state['business_unit_id'] : [];
      this.workstreamFilter = Array.isArray(state['workstream_id']) ? state['workstream_id'] : [];
      this.stageFilter = typeof state['stage'] === 'string' ? state['stage'] : '';
      this.priorityFilter = Array.isArray(state['priority']) ? state['priority'] : [];
      this.tagFilter = Array.isArray(state['tag']) ? state['tag'] : [];
    } catch {
      localStorage.removeItem(FILTER_STATE_KEY);
    }
  }

  private currentFilterState(): Record<string, string | string[]> {
    return {
      search: this.searchValue.trim(),
      rag_status: this.ragFilter,
      business_unit_id: this.businessUnitFilter,
      workstream_id: this.workstreamFilter,
      stage: this.stageFilter,
      priority: this.priorityFilter,
      tag: this.tagFilter,
      page: String(this.page),
      page_size: String(this.pageSize),
      sort_by: this.sortBy,
      sort_desc: String(this.sortDirection === 'desc'),
      include_archived: String(this.includeArchived),
    };
  }

  private queryParamsFromState(state: Record<string, string | string[]>): Record<string, string | null> {
    return Object.fromEntries(
      Object.entries(state).map(([key, value]) => [
        key,
        Array.isArray(value) ? (value.length ? value.join(',') : null) : (value || null),
      ])
    );
  }

  private hasQueryFilters(params: { get: (key: string) => string | null }): boolean {
    return ['search', 'rag_status', 'business_unit_id', 'workstream_id', 'stage', 'priority', 'tag', 'page', 'page_size', 'sort_by', 'sort_desc', 'include_archived']
      .some(key => params.get(key));
  }

  private parseFilterParam(value: string | null): string[] {
    if (!value) return [];
    return value.split(',').map(item => item.trim()).filter(Boolean);
  }

  private filterValues(key: PipelineMultiFilterKey): string[] {
    if (key === 'business_unit_id') return this.businessUnitFilter;
    if (key === 'workstream_id') return this.workstreamFilter;
    if (key === 'priority') return this.priorityFilter;
    return this.tagFilter;
  }

  private setFilterValues(key: PipelineMultiFilterKey, values: string[]): void {
    if (key === 'business_unit_id') this.businessUnitFilter = values;
    if (key === 'workstream_id') this.workstreamFilter = values;
    if (key === 'priority') this.priorityFilter = values;
    if (key === 'tag') this.tagFilter = values;
  }

  toggleRow(id: string): void {
    const s = new Set(this.expandedRows());
    s.has(id) ? s.delete(id) : s.add(id);
    this.expandedRows.set(s);
  }

  isExpanded(id: string): boolean {
    return this.expandedRows().has(id);
  }

  setRowHover(event: MouseEvent, hovering: boolean): void {
    const el = event.currentTarget as HTMLElement;
    if (!this.isExpanded(el.getAttribute('data-id') ?? '')) {
      el.style.background = hovering ? 'var(--t-surface-raised)' : 'var(--t-surface)';
    }
  }

  ragColor(rag: string): string {
    return rag === 'red' ? 'var(--t-red)' : rag === 'amber' ? 'var(--t-amber)' : 'var(--t-green)';
  }

  pressureColor(score: string | null): string {
    if (!score) return 'var(--t-text-secondary)';
    const n = +score;
    return n >= 6.7 ? 'var(--t-red)' : n >= 3.4 ? 'var(--t-amber)' : 'var(--t-green)';
  }

  formatValue(v: string | null): string {
    if (!v) return '—';
    const n = parseFloat(v);
    if (!n) return '—';
    return n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(1)}m`
         : n >= 1_000    ? `$${(n / 1_000).toFixed(0)}k`
                         : `$${n.toFixed(0)}`;
  }

  stageTotalValue(stage: string): string {
    const items = this.grouped()[stage] ?? [];
    const total = items.reduce((s, i) => s + (parseFloat(i.planned_value_base ?? '0') || 0), 0);
    return total > 0 ? this.formatValue(String(total)) : '';
  }

  private configuredStageOptions(): FilterOption[] {
    const options: FilterOption[] = [];
    for (const gate of this.stageDefinitions().sort((a, b) => (a.gate_number || 0) - (b.gate_number || 0))) {
      for (const stage of [gate.from_stage, gate.to_stage]) {
        if (stage && !options.some(option => option.id === stage)) {
          options.push({ id: stage, name: this.labelize(stage) });
        }
      }
    }
    return options;
  }

  labelize(value: string): string {
    return value
      .replace(/[_-]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .replace(/\b\w/g, c => c.toUpperCase());
  }

  capitalize(s: string): string {
    return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
  }

  formatType(t: string | null): string {
    if (!t) return '—';
    return t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }
}
