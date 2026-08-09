import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { App } from './app';
import { ApiService } from './core/services/api.service';
import { AuthService } from './core/services/auth.service';
import { LoadingService } from './core/services/loading.service';
import { ThemeService } from './core/services/theme.service';
import { hasOperatingModelPermission, operatingModelRoleLabel, type OperatingModelPermission } from './core/rbac/operating-model-permissions';

@Component({ standalone: true, template: '' })
class EmptyRouteComponent {}

describe('App', () => {
  const authUser = signal<any | null>({ display_name: 'Test User', role: 'transformation_office' });
  const isAuthenticated = signal(true);
  const loadingVisible = signal(false);
  const loadingProgress = signal(0);
  const loadingMessage = signal('Coffee-compatible loading in progress.');
  let role = 'transformation_office';
  let apiPostCalls: unknown[] = [];
  let logoutCalled = false;
  let themeToggleCalled = false;
  const dashboardConfigResponse = {
    dashboards: [
      { dashboard_key: 'executive_dashboard', label: 'Operational Dashboard', route_path: '/dashboard', menu_group: 'dashboard', icon: 'grid', display_order: 10, is_enabled: true },
      { dashboard_key: 'financial_overview', label: 'Financial Dashboard', route_path: '/financials', menu_group: 'dashboard', icon: 'payments', display_order: 20, is_enabled: true },
      { dashboard_key: 'initiative_portfolio', label: 'Initiative Portfolio', route_path: '/financials/initiative-portfolio', menu_group: 'dashboard', icon: 'table_chart', display_order: 30, is_enabled: true },
      { dashboard_key: 'investments_payback', label: 'Investments & Payback', route_path: '/financials/investments-payback', menu_group: 'hidden', icon: 'request_quote', display_order: 40, is_enabled: true },
      { dashboard_key: 'bankable_plan', label: 'Bankable Plans', route_path: '/financials/bankable-plan', menu_group: 'financial_operations', icon: 'account_balance', display_order: 150, is_enabled: true },
      { dashboard_key: 'benefits_register', label: 'Benefits Register', route_path: '/financials/benefits-register', menu_group: 'financial_operations', icon: 'fact_check', display_order: 140, is_enabled: true },
      { dashboard_key: 'benefit_tracking', label: 'Benefit Ledger', route_path: '/financials/benefit-tracking', menu_group: 'financial_operations', icon: 'trending_up', display_order: 130, is_enabled: true },
      { dashboard_key: 'waterline', label: 'Waterline & Target Locks', route_path: '/financials/waterline', menu_group: 'financial_operations', icon: 'water_drop', display_order: 160, is_enabled: true },
      { dashboard_key: 'control_tower', label: 'Control Tower', route_path: '/reports/control-tower', menu_group: 'hidden', icon: 'summarize', display_order: 90, is_enabled: true },
      { dashboard_key: 'shared_costs', label: 'Shared Costs', route_path: '/shared-costs', menu_group: 'financial_operations', icon: 'account_balance', display_order: 170, is_enabled: true },
    ],
  };

  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: (query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        addListener: () => undefined,
        removeListener: () => undefined,
        dispatchEvent: () => false,
      }),
    });
  });

  beforeEach(() => {
    localStorage.clear();
    role = 'transformation_office';
    apiPostCalls = [];
    logoutCalled = false;
    themeToggleCalled = false;
    authUser.set({ display_name: 'Test User', role: 'transformation_office' });
    isAuthenticated.set(true);
    loadingVisible.set(false);
    loadingProgress.set(0);
    loadingMessage.set('Coffee-compatible loading in progress.');
  });

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter([
          { path: 'dashboard', component: EmptyRouteComponent },
          { path: 'meetings', component: EmptyRouteComponent },
          { path: 'people', component: EmptyRouteComponent },
          { path: 'platform', component: EmptyRouteComponent },
          { path: 'platform/guides', component: EmptyRouteComponent },
          { path: 'profile', component: EmptyRouteComponent },
          { path: 'auth/login', component: EmptyRouteComponent },
        ]),
        {
          provide: AuthService,
          useValue: {
            user: authUser,
            isAuthenticated,
            getRole: () => role,
            hasPermission: (permission: OperatingModelPermission) =>
              hasOperatingModelPermission(role, permission),
            roleLabel: (value?: string | null) => operatingModelRoleLabel(value ?? role),
            logout: () => {
              logoutCalled = true;
            },
          },
        },
        {
          provide: ThemeService,
          useValue: {
            isDark: signal(false),
            toggle: () => {
              themeToggleCalled = true;
            },
          },
        },
        {
          provide: LoadingService,
          useValue: {
            visible: loadingVisible,
            progress: loadingProgress,
            message: loadingMessage,
            beginNavigation: () => undefined,
            endNavigation: () => undefined,
          },
        },
        {
          provide: ApiService,
          useValue: {
            get: () => of(dashboardConfigResponse),
            post: (...args: unknown[]) => {
              apiPostCalls.push(args);
              return of({
                response: 'Two initiatives are at risk.',
                sources: [{ label: 'Portfolio', source_type: 'initiatives' }],
              });
            },
          },
        },
      ],
    }).compileComponents();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render the application shell', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('main')).toBeTruthy();
  });

  it('should render tenant chrome, navigation, and loading state', async () => {
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/dashboard');
    loadingVisible.set(true);
    loadingProgress.set(42);

    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('header')).toBeTruthy();
    expect(compiled.textContent).toContain('Dashboard');
    expect(compiled.textContent).toContain('Transformation Management');
    expect(compiled.textContent).toContain('Financial Operations');
    expect(compiled.textContent).toContain('Governance & Cadence');
    expect(compiled.textContent).toContain('People');
    expect(compiled.textContent).not.toContain('More');
    expect(compiled.textContent).not.toContain('Control Tower');
    expect(compiled.textContent).not.toContain('Financials');
    expect(compiled.textContent).not.toContain('Reports');
    expect(compiled.textContent).toContain('Workspace sync');
    expect(compiled.textContent).toContain('Coffee-compatible loading in progress.');
    expect((fixture.componentInstance as any).homeLink()).toBe('/dashboard');
    expect((fixture.componentInstance as any).canManageTenant()).toBe(true);
  });

  it('should expose only the two consolidated dashboards and initiative portfolio', () => {
    const fixture = TestBed.createComponent(App);
    const navItems = (fixture.componentInstance as any).navItems;

    expect(navItems.some((item: any) => item.label === 'Financials')).toBe(false);
    expect(navItems.some((item: any) => item.label === 'Reports')).toBe(false);
    expect(navItems.some((item: any) => item.label === 'Admin')).toBe(false);

    const dashboard = navItems.find((item: any) => item.label === 'Dashboard');
    expect(dashboard.children?.map((child: any) => child.path)).toEqual([
      '/dashboard',
      '/financials',
      '/financials/initiative-portfolio',
    ]);
  });

  it('should split operations into transformation, financial, and governance navigation without duplicate routes', () => {
    const fixture = TestBed.createComponent(App);
    const component = fixture.componentInstance as any;

    const transformation = component.primaryNavItems.find((item: any) => item.path === '/operations/transformation');
    const financial = component.primaryNavItems.find((item: any) => item.path === '/operations/financial');
    const governance = component.primaryNavItems.find((item: any) => item.path === '/operations/governance');
    expect(transformation.children.map((item: any) => item.path)).toEqual([
      '/initiatives/pipeline',
      '/progress',
      '/progress/roadmap',
      '/progress/action-items',
      '/progress/status-updates',
      '/pmo/risks',
      '/pmo/kpis',
    ]);
    expect(financial.children.map((item: any) => item.path)).toContain('/financials/benefit-tracking');
    expect(financial.children.map((item: any) => item.path)).toContain('/shared-costs');
    expect(governance.children.map((item: any) => item.path)).toEqual(['/pmo/governance', '/meetings']);
    const operationPaths = [transformation, financial, governance].flatMap((item: any) => item.children.map((child: any) => child.path));
    expect(operationPaths).not.toContain('/progress/dependencies');
    expect(new Set(operationPaths).size).toBe(operationPaths.length);
    expect(component.primaryNavItems.map((item: any) => item.path)).toContain('/people');
    expect(component.primaryNavItems.map((item: any) => item.path)).toEqual([
      '/dashboard',
      '/operations/transformation',
      '/operations/financial',
      '/operations/governance',
      '/people',
    ]);
    expect(component.primaryNavItems.map((item: any) => item.label)).not.toContain('User Guides');
    expect(component.overflowNavItems).toEqual([]);
  });

  it('should navigate to people from the primary top navigation', async () => {
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/dashboard');

    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const peopleLink = compiled.querySelector<HTMLAnchorElement>('header nav a[href="/people"]');
    expect(peopleLink).toBeTruthy();

    peopleLink?.click();
    await fixture.whenStable();

    expect(router.url).toBe('/people');
  });

  it('should render platform-only navigation for platform admins', async () => {
    const router = TestBed.inject(Router);
    role = 'platform_admin';
    authUser.set({ display_name: 'Platform Admin', role });
    await router.navigateByUrl('/platform');

    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.textContent).toContain('Platform');
    expect(compiled.textContent).toContain('User Guides');
    expect(compiled.textContent).not.toContain('Financials');
    expect((fixture.componentInstance as any).primaryNavItems.map((item: any) => item.path)).toEqual([
      '/platform',
      '/platform/guides',
    ]);
    expect((fixture.componentInstance as any).homeLink()).toBe('/platform');
    expect((fixture.componentInstance as any).isPlatformAdmin()).toBe(true);
  });

  it('should detect overflow routes and hide chrome on public pages', async () => {
    const router = TestBed.inject(Router);
    const fixture = TestBed.createComponent(App);

    await router.navigateByUrl('/meetings');
    expect((fixture.componentInstance as any).isOverflowRouteActive()).toBe(false);
    expect((fixture.componentInstance as any).showAppChrome()).toBe(true);

    await router.navigateByUrl('/auth/login');
    expect((fixture.componentInstance as any).showAppChrome()).toBe(false);
  });

  it('should send assistant messages and append sourced responses', () => {
    const fixture = TestBed.createComponent(App);
    const component = fixture.componentInstance as any;

    component.aiQueryText.set('Show me at-risk initiatives');
    component.sendMessage();

    expect(apiPostCalls).toEqual([['/ai/chat', { query: 'Show me at-risk initiatives' }]]);
    expect(component.aiQueryText()).toBe('');
    expect(component.aiLoading()).toBe(false);
    expect(component.messages().length).toBe(2);
    expect(component.messages()[1].sources[0].label).toBe('Portfolio');
  });

  it('should ignore empty assistant submissions and busy submissions', () => {
    const fixture = TestBed.createComponent(App);
    const component = fixture.componentInstance as any;

    component.sendMessage();
    component.aiQueryText.set('Summarize the portfolio');
    component.aiLoading.set(true);
    component.sendMessage();

    expect(apiPostCalls).toEqual([]);
    expect(component.messages()).toEqual([]);
  });

  it('should open account menu and call logout from shell controls', async () => {
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/dashboard');

    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    compiled.querySelector<HTMLButtonElement>('button[aria-label="Toggle theme"]')?.click();
    compiled.querySelector<HTMLButtonElement>('button[aria-label="Open user menu"]')?.click();
    fixture.detectChanges();
    expect(compiled.textContent).toContain('Profile');
    Array.from(compiled.querySelectorAll<HTMLButtonElement>('button')).find(button => button.textContent?.includes('Logout'))?.click();

    expect(themeToggleCalled).toBe(true);
    expect(logoutCalled).toBe(true);
  });
});
