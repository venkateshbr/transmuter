import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap } from '@angular/router';
import { BehaviorSubject, Observable, Subject, of } from 'rxjs';
import { ApiService } from '../../core/services/api.service';
import { PlatformGuidesComponent } from './platform-guides.component';

describe('PlatformGuidesComponent', () => {
  const items = [
    {
      slug: 'administration',
      category: 'Administration',
      title: 'Transmuter Administration Guide',
      summary: 'Configure a tenant and operate the portfolio.',
      reviewed_at: '2026-08-04',
    },
    {
      slug: 'user-operations',
      category: 'Users',
      title: 'Transmuter User Operations Guide',
      summary: 'Operate the complete transformation workflow.',
      reviewed_at: '2026-08-04',
    },
    {
      slug: 'dashboards-reporting',
      category: 'Users',
      title: 'Transmuter Dashboard and Reporting Guide',
      summary: 'Interpret and customize decision surfaces.',
      reviewed_at: '2026-08-09',
    },
    {
      slug: 'platform-design',
      category: 'Design',
      title: 'Transmuter Platform Design and Traceability Guide',
      summary: 'Trace business features through UI, API, logic, and data.',
      reviewed_at: '2026-08-09',
    },
  ];
  let routeParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let getCalls: string[];
  let navigateCalls: unknown[][];

  beforeEach(async () => {
    routeParams = new BehaviorSubject(convertToParamMap({}));
    getCalls = [];
    navigateCalls = [];
    await TestBed.configureTestingModule({
      imports: [PlatformGuidesComponent],
      providers: [
        {
          provide: ApiService,
          useValue: {
            get: (path: string) => {
              getCalls.push(path);
              if (path === '/platform/guides') return of({ items });
              const item = items.find(candidate => path.endsWith(candidate.slug)) || items[0];
              return of({ ...item, html: '<h1>Source title</h1><h2>Workflow</h2><table><tr><td>Evidence</td></tr></table>' });
            },
          },
        },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: routeParams },
        },
        {
          provide: Router,
          useValue: {
            navigate: (...args: unknown[]) => {
              navigateCalls.push(args);
              routeParams.next(convertToParamMap({ slug: (args[0] as string[])[1] }));
              return Promise.resolve(true);
            },
          },
        },
      ],
    }).compileComponents();
  });

  it('loads and formats the canonical published guide library', () => {
    const fixture = TestBed.createComponent(PlatformGuidesComponent);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(getCalls).toEqual(['/platform/guides', '/platform/guides/administration']);
    expect(compiled.textContent).toContain('User guides and tutorials');
    expect(compiled.textContent).toContain('Transmuter Administration Guide');
    expect(compiled.textContent).toContain('Transmuter Platform Design and Traceability Guide');
    expect(componentText(compiled)).toContain('4Published guides');
    expect(compiled.querySelector('[data-testid="published-guide"] h2')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="published-guide"] table')).toBeTruthy();
  });

  it('filters guides and opens the selected canonical source', async () => {
    const fixture = TestBed.createComponent(PlatformGuidesComponent);
    fixture.detectChanges();
    const component = fixture.componentInstance as any;

    component.query.set('operations');
    fixture.detectChanges();
    expect(component.filteredGuides().map((item: any) => item.slug)).toEqual(['user-operations']);

    component.openGuide('user-operations');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(getCalls.at(-1)).toBe('/platform/guides/user-operations');
    expect(navigateCalls.at(-1)?.[0]).toEqual(['/platform/guides', 'user-operations']);
    expect(component.guide().title).toBe('Transmuter User Operations Guide');
  });

  it('follows browser history and cancels an obsolete guide request', () => {
    const pending = new Subject<unknown>();
    let cancelled = false;
    const api = TestBed.inject(ApiService);
    const originalGet = api.get.bind(api);
    api.get = ((path: string) => path.endsWith('/user-operations')
      ? new Observable<unknown>(subscriber => {
        const subscription = pending.subscribe(subscriber);
        return () => { cancelled = true; subscription.unsubscribe(); };
      })
      : originalGet(path)) as typeof api.get;
    const fixture = TestBed.createComponent(PlatformGuidesComponent);
    fixture.detectChanges();
    routeParams.next(convertToParamMap({ slug: 'user-operations' }));
    expect((fixture.componentInstance as any).loading()).toBe(true);
    routeParams.next(convertToParamMap({ slug: 'administration' }));
    pending.next({ ...items[1], html: '<p>Late response</p>' });
    expect(cancelled).toBe(true);
    expect((fixture.componentInstance as any).guide().slug).toBe('administration');
    fixture.destroy();
  });
});

function componentText(element: HTMLElement): string {
  return (element.textContent || '').replace(/\s+/g, ' ').trim();
}
