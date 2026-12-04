/**
 * The copied text must show what the result tables show. These tests render the real BGP and
 * traceroute tables and compare each cell, or the tooltip that names it, with the copied text.
 *
 * Testing Library treats the rendered table as outside the accessibility tree under jsdom, so
 * rows and cells are found with DOM queries, and role queries inside them pass `hidden: true`.
 */
import { act, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { makeConfig, renderWithProviders, testConfig } from '~/__tests__/render';
import { BGPTable } from '~/components/output/bgp-table';
import { TracerouteTable } from '~/components/output/traceroute-table';
import { HyperglassContext } from '~/context';
import { useTableToString } from './use-table-to-string';

import type { Config } from '~/types';

// Icons load through dynamic imports. Render each as a marker naming the icon, so a test can
// tell which one a cell shows (the active route's check or the inactive route's cross).
vi.mock('~/elements', async importOriginal => {
  const actual = await importOriginal<typeof import('~/elements')>();
  return {
    ...actual,
    DynamicIcon: ({ icon }: { icon: Record<string, string> }) => (
      <span data-icon={Object.values(icon).join()} />
    ),
  };
});

const config = makeConfig({
  // The fixture hides the Active column; show it to compare it too.
  parsedDataFields: testConfig.parsedDataFields.map(([header, accessor, align]) =>
    accessor === 'active' ? [header, accessor, 'center'] : [header, accessor, align],
  ) as Config['parsedDataFields'],
  web: {
    text: {
      noValue: 'n. d.',
      asPathInternal: 'Interne',
      noCommunities: 'Aucune communauté',
      noExtCommunities: 'Aucune communauté étendue',
      rpkiInvalid: 'Invalide',
      rpkiValid: 'Valide',
      rpkiUnknown: 'Aucun ROA',
      rpkiUnverified: 'Non vérifié',
    },
  },
});

/** Run the copy function for `data` with `config`. */
function copy(target: string, data: QueryResponse): string {
  const wrapper = ({ children }: { children: React.ReactNode }): JSX.Element => (
    <HyperglassContext.Provider value={config as Config}>{children}</HyperglassContext.Provider>
  );
  const { result } = renderHook(() => useTableToString([target], data), { wrapper });
  return result.current();
}

/** The body rows of the only table on the page, each as its list of cells. */
function tableRows(): HTMLElement[][] {
  const rows = Array.from(document.querySelectorAll<HTMLElement>('tbody tr'));
  return rows.map(row => Array.from(row.querySelectorAll<HTMLElement>('td')));
}

/**
 * Hover `element` and wait as long as a tooltip takes to open. `noTooltip` asserts after this,
 * and the tests that use it first check, with this same wait, that a tooltip does open.
 */
async function hoverAndSettle(element: Element): Promise<void> {
  await userEvent.hover(element);
  await act(() => new Promise(resolve => setTimeout(resolve, 0)));
}

/** Assert that hovering `element` opens no tooltip and that nothing describes it. */
async function expectNoTooltip(element: Element): Promise<void> {
  await hoverAndSettle(element);
  expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  expect(element).not.toHaveAttribute('aria-describedby');
}

/** Hover `element` and return the text of the tooltip it opens, then close it. */
async function tooltipText(element: Element): Promise<string> {
  await hoverAndSettle(element);
  // Synchronous on purpose: proves `hoverAndSettle` waits long enough for `expectNoTooltip`.
  const text = screen.getByRole('tooltip').textContent ?? '';
  await userEvent.unhover(element);
  await waitFor(() => expect(screen.queryByRole('tooltip')).not.toBeInTheDocument());
  return text;
}

/** The copied BGP text as one `{header: value}` record per route. */
function copiedRoutes(output: StructuredResponse): Record<string, string>[] {
  const text = copy('192.0.2.0/24', { output, timestamp: '2026-01-01 00:00:00' } as QueryResponse);
  const records: Record<string, string>[] = [];
  let last = '';
  for (const line of text.split('\n')) {
    const route = line.match(/^ {2}- ([^:]+): (.*)$/);
    const field = line.match(/^ {4}- ([^:]+): ?(.*)$/);
    const item = line.match(/^ {6}- (.*)$/);
    if (route) {
      records.push({ [route[1]]: route[2] });
    } else if (field) {
      last = field[1];
      records[records.length - 1][last] = field[2];
    } else if (item) {
      const record = records[records.length - 1];
      record[last] = [record[last], item[1]].filter(Boolean).join('\n');
    }
  }
  return records;
}

/** The BGP table's cells for each route, keyed by column header. */
function tableRoutes(): Record<string, HTMLElement>[] {
  const headers = config.parsedDataFields.filter(([, , align]) => align !== null);
  return tableRows().map(cells =>
    Object.fromEntries(headers.map(([header], i) => [header, cells[i]])),
  );
}

/** A BGP response holding `routes`. */
function bgpOutput(routes: Record<string, unknown>[]): StructuredResponse {
  return {
    vrf: 'default',
    count: routes.length,
    routes,
    winning_weight: 'high',
    asn_organizations: { '64496': { name: 'Example Networks' } },
  } as unknown as StructuredResponse;
}

// 2026-11-24 10:00:00 UTC; the first route was learned two hours before.
const NOW = Date.UTC(2026, 10, 24, 10, 0, 0);
const TWO_HOURS = 2 * 60 * 60;

describe('copied BGP routes match the table', () => {
  beforeEach(() => {
    // Only `Date` is faked, so the age and its time are the same in the table and the copy.
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(NOW);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  const output = bgpOutput([
    {
      prefix: '2001:db8:1000::/36',
      active: true,
      age: TWO_HOURS,
      weight: 0,
      med: 0,
      local_preference: 100,
      as_path: [64496, 64497],
      communities: ['64496:100', '64496:200,customer'],
      ext_communities: ['RT:64496:1', 'SoO:64496:2'],
      next_hop: '2001:db8::1',
      next_hop_asn: 'AS64496',
      next_hop_org: 'Example Networks',
      source_as: 64497,
      source_rid: '192.0.2.1',
      peer_rid: '2001:db8::2',
      rpki_state: 1,
      filtered: false,
    },
    {
      // Parser placeholders for missing values.
      prefix: '192.0.2.0/24',
      active: false,
      age: -1,
      weight: 100,
      med: null,
      local_preference: 'None',
      as_path: [],
      communities: [],
      next_hop: '192.0.2.254',
      next_hop_asn: null,
      next_hop_org: 'None',
      source_as: null,
      source_rid: 'None',
      peer_rid: '',
      rpki_state: 0,
      filtered: false,
    },
    {
      // Missing values the other columns can have.
      prefix: '198.51.100.0/24',
      active: false,
      age: null,
      weight: null,
      med: 10,
      local_preference: 200,
      as_path: [64500],
      communities: ['64500:1'],
      next_hop: null,
      next_hop_asn: null,
      next_hop_org: null,
      source_as: 64500,
      source_rid: null,
      peer_rid: 'None',
      rpki_state: 2,
      filtered: false,
    },
  ]);

  it('copies the same plain values, with the configured blank for missing ones', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const table = tableRoutes();

    expect(table).toHaveLength(3);
    for (const [i, cells] of table.entries()) {
      for (const header of ['Local Preference', 'MED', 'Peer']) {
        expect(copied[i][header]).toBe(cells[header].textContent);
      }
      expect(copied[i].Prefix.replace(/ \((active path|candidate|filtered)\)$/, '')).toBe(
        cells.Prefix.textContent,
      );
    }
    expect(copied[1].MED).toBe('n. d.');
    expect(copied[1]['Local Preference']).toBe('n. d.');
    expect(copied[1].Peer).toBe('n. d.');
    expect(copied[2].Peer).toBe('n. d.');
  });

  it('copies the weight the table shows, with the configured blank for a missing one', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);

    // A weight cell also holds its tooltip's description for screen readers.
    const shown = tableRoutes().map(
      cells => (cells.Weight.querySelector('[tabindex]') ?? cells.Weight).textContent,
    );
    expect(copied.map(route => route.Weight)).toEqual(shown);
    expect(shown).toEqual(['0', '100', 'n. d.']);
  });

  it('copies the age and its tooltip time, and leaves it out when the table hides it', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [first, second, third] = tableRoutes();

    const age = first.Age.querySelector('[tabindex]') as Element;
    const description = document.getElementById(age.getAttribute('aria-describedby') ?? '');
    expect(copied[0].Age).toBe(`${age.textContent} (${description?.textContent})`);
    expect(copied[0].Age).toBe('2 hours (Tue, Nov 24, 2026, 08:00:00 UTC)');

    for (const [i, cells] of [second, third].entries()) {
      expect(cells.Age.textContent).toBe('');
      expect(copied[i + 1]).not.toHaveProperty('Age');
    }
  });

  it('copies whether the route is active as the table marks it', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);

    const marked = tableRoutes().map(cells => {
      const icon = cells.Active.querySelector('[data-icon]')?.getAttribute('data-icon');
      return { FaCheckCircle: 'yes', MdCancel: 'no' }[icon ?? ''];
    });
    expect(copied.map(route => route.Active)).toEqual(marked);
    expect(marked).toEqual(['yes', 'no', 'no']);
  });

  it('copies the originator only when the table shows it', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const table = tableRoutes();

    expect(copied[0].Originator).toBe(table[0].Originator.textContent);
    for (const i of [1, 2]) {
      expect(table[i].Originator.textContent).toBe('');
      expect(copied[i]).not.toHaveProperty('Originator');
    }
  });

  it('copies the RPKI label the table shows', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);

    for (const [i, cells] of tableRoutes().entries()) {
      const icon = cells['RPKI State'].firstElementChild as Element;
      expect(copied[i]['RPKI State']).toBe(await tooltipText(icon));
    }
    expect(copied.map(route => route['RPKI State'])).toEqual(['Valide', 'Invalide', 'Aucun ROA']);
  });

  it('copies each ASN of the AS path with the name its tooltip shows', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [first, second] = tableRoutes();

    const links = within(first['AS Path']).getAllByRole('link', { hidden: true });
    expect(links.map(link => link.textContent)).toEqual(['64496', '64497']);
    expect(copied[0]['AS Path']).toBe(`${await tooltipText(links[0])} → 64497`);
    expect(copied[0]['AS Path']).toBe('64496 - Example Networks → 64497');

    expect(copied[1]['AS Path']).toBe(
      within(second['AS Path']).getByRole('img', { hidden: true }).getAttribute('aria-label'),
    );
  });

  it('copies the next hop with the ASN and name its tooltip shows', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [first, second, third] = tableRoutes();

    const ip = within(first['Next Hop']).getByText('2001:db8::1');
    expect(copied[0]['Next Hop']).toBe(`2001:db8::1 (${await tooltipText(ip)})`);
    expect(copied[0]['Next Hop']).toBe('2001:db8::1 (64496 - Example Networks)');

    // A placeholder organisation is no enrichment: no tooltip, nothing added.
    expect(copied[1]['Next Hop']).toBe(second['Next Hop'].textContent);
    await expectNoTooltip(within(second['Next Hop']).getByText('192.0.2.254'));

    // A missing next hop shows the configured blank.
    expect(third['Next Hop'].textContent).toBe('n. d.');
    expect(copied[2]['Next Hop']).toBe('n. d.');
  });

  it('copies the communities the table lists, or its no-communities label', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [first, second] = tableRoutes();

    const listed = Array.from(
      within(first.Communities).getByRole('menu', { hidden: true }).children,
    ).map(item => item.textContent);
    expect(listed).toEqual(['64496:100', '64496:200 - customer']);
    expect(copied[0].Communities.split('\n')).toEqual(listed);

    expect(copied[1].Communities).toBe(
      within(second.Communities).getByRole('img', { hidden: true }).getAttribute('aria-label'),
    );
  });

  it('copies the extended communities the table lists, or its no-extended-communities label (#653)', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [first, second] = tableRoutes();
    const header = 'Extended Communities';

    const listed = Array.from(
      within(first[header]).getByRole('menu', { hidden: true }).children,
    ).map(item => item.textContent);
    expect(listed).toEqual(['RT:64496:1', 'SoO:64496:2']);
    expect(copied[0][header].split('\n')).toEqual(listed);

    // The second route has no `ext_communities`, as in a result shared before the field existed.
    expect(copied[1][header]).toBe('Aucune communauté étendue');
    expect(
      within(second[header]).getByRole('img', { hidden: true }).getAttribute('aria-label'),
    ).toBe('Aucune communauté étendue');
  });
});

describe('a copied route with an RPKI state the UI does not know', () => {
  const output = bgpOutput([
    {
      prefix: '2001:db8:2000::/36',
      active: true,
      age: -1,
      weight: 0,
      med: 0,
      local_preference: 100,
      as_path: [64496],
      communities: [],
      next_hop: '2001:db8::1',
      source_as: 64496,
      source_rid: '',
      peer_rid: '2001:db8::2',
      rpki_state: 7,
      filtered: false,
    },
  ]);

  it('shows and copies the unverified label', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes(output);
    const [cells] = tableRoutes();

    const icon = cells['RPKI State'].firstElementChild as Element;
    expect(copied[0]['RPKI State']).toBe(await tooltipText(icon));
    expect(copied[0]['RPKI State']).toBe('Non vérifié');
  });
});

describe('copied traceroute hops match the table', () => {
  const blankHop: TracerouteHop = {
    hop_number: 1,
    ip_address: null,
    display_ip: null,
    hostname: null,
    rtt1: null,
    rtt2: null,
    rtt3: null,
    loss_pct: null,
    sent_count: null,
    last_rtt: null,
    avg_rtt: null,
    best_rtt: null,
    worst_rtt: null,
    asn: null,
    org: null,
    prefix: null,
    country: null,
    rir: null,
    allocated: null,
  };
  const hops: TracerouteHop[] = [
    {
      ...blankHop,
      hop_number: 1,
      ip_address: '2001:db8::1:2:3:4',
      display_ip: '2001:db8::1…',
      hostname: 'core1.example.net',
      loss_pct: 0,
      sent_count: 3,
      last_rtt: 1.04,
      avg_rtt: 1.26,
      best_rtt: 0.98,
      worst_rtt: 2.5,
      asn: '64496',
      org: 'Example Networks',
    },
    {
      ...blankHop,
      hop_number: 2,
      ip_address: '192.0.2.10',
      hostname: 'None',
      loss_pct: 25,
      sent_count: 4,
      last_rtt: 3,
      asn: 'IXP',
      org: 'None',
    },
    // Parser placeholders for missing values.
    {
      ...blankHop,
      hop_number: 3,
      ip_address: 'None',
      display_ip: 'null',
      hostname: '',
      asn: 'null',
    },
    // Nothing at all, not even the loss or the probe count.
    { ...blankHop, hop_number: 4 },
  ];
  const output = {
    target: '2001:db8::ffff',
    source: 'router1',
    hops,
    max_hops: 30,
    packet_size: 60,
  } as unknown as TracerouteResult;

  function copiedRows(): string[][] {
    const text = copy('2001:db8::ffff', {
      output,
      timestamp: '2026-01-01 00:00:00',
    } as unknown as QueryResponse);
    const lines = text.split('\n');
    const start = lines.findIndex(line => line.startsWith('Hop')) + 2;
    return lines.slice(start).map(line => line.trim().split(/\s{2,}/));
  }

  it('copies every cell as the table shows it', () => {
    renderWithProviders(<TracerouteTable>{output}</TracerouteTable>, { config });
    const shown = tableRows().map(cells => cells.map(cell => cell.textContent));

    expect(copiedRows()).toEqual(shown);
  });

  it('copies missing values as the traceroute blank, not as zero', () => {
    const rows = copiedRows();

    expect(rows[3]).toEqual(['4', '—', '—', '—', '—', '—', '*', '*', '*', '*']);
    expect(rows[2].slice(1, 4)).toEqual(['—', '—', '—']);
  });
});
