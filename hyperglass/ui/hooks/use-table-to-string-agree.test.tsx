/**
 * The copied text must show what the result tables show. These tests render the real BGP and
 * traceroute tables and compare each cell, or the tooltip that names it, with the copied text.
 *
 * Testing Library treats the rendered table as outside the accessibility tree under jsdom, so
 * rows and cells are found with DOM queries, and role queries inside them pass `hidden: true`.
 */
import { renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { makeConfig, renderWithProviders } from '~/__tests__/render';
import { BGPTable } from '~/components/output/bgp-table';
import { TracerouteTable } from '~/components/output/traceroute-table';
import { HyperglassContext } from '~/context';
import { useTableToString } from './use-table-to-string';

import type { Config } from '~/types';

const config = makeConfig({
  web: {
    text: {
      noValue: 'n. d.',
      asPathInternal: 'Interne',
      noCommunities: 'Aucune communauté',
      rpkiValid: 'Valide',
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

/** Hover `element` and return the text of the tooltip it opens, then close it. */
async function tooltipText(element: Element): Promise<string> {
  await userEvent.hover(element);
  const tooltip = await screen.findByRole('tooltip');
  const text = tooltip.textContent ?? '';
  await userEvent.unhover(element);
  await waitFor(() => expect(screen.queryByRole('tooltip')).not.toBeInTheDocument());
  return text;
}

describe('copied BGP routes match the table', () => {
  const routes = [
    {
      prefix: '2001:db8:1000::/36',
      active: true,
      age: -1,
      weight: 0,
      med: 0,
      local_preference: 100,
      as_path: [64496, 64497],
      communities: ['64496:100', '64496:200,customer'],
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
      // Missing values, parser placeholders, and an RPKI state the UI doesn't know.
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
      rpki_state: 7,
      filtered: false,
    },
  ];
  const output = {
    vrf: 'default',
    count: routes.length,
    routes,
    winning_weight: 'high',
    asn_organizations: { '64496': { name: 'Example Networks' } },
  } as unknown as StructuredResponse;

  /** The copied text as one `{header: value}` record per route. */
  function copiedRoutes(): Record<string, string>[] {
    const text = copy('192.0.2.0/24', {
      output,
      timestamp: '2026-01-01 00:00:00',
    } as QueryResponse);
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

  /** The table's cells for each route, keyed by column header. */
  function tableRoutes(): Record<string, HTMLElement>[] {
    const headers = config.parsedDataFields.filter(([, , align]) => align !== null);
    return tableRows().map(cells =>
      Object.fromEntries(headers.map(([header], i) => [header, cells[i]])),
    );
  }

  it('copies the same plain values, with the configured blank for missing ones', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes();
    const table = tableRoutes();

    for (const [i, cells] of table.entries()) {
      for (const header of ['Local Preference', 'MED', 'Peer']) {
        expect(copied[i][header]).toBe(cells[header].textContent);
      }
      // The weight cell also holds its tooltip's description for screen readers.
      expect(copied[i].Weight).toBe(cells.Weight.querySelector('[tabindex]')?.textContent);
      expect(copied[i].Prefix.replace(/ \((active path|candidate|filtered)\)$/, '')).toBe(
        cells.Prefix.textContent,
      );
    }
    expect(copied[1].MED).toBe('n. d.');
    expect(copied[1]['Local Preference']).toBe('n. d.');
    expect(copied[1].Peer).toBe('n. d.');
  });

  it('copies the originator only when the table shows it', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes();
    const table = tableRoutes();

    expect(copied[0].Originator).toBe(table[0].Originator.textContent);
    expect(table[1].Originator.textContent).toBe('');
    expect(copied[1]).not.toHaveProperty('Originator');
  });

  it('copies the RPKI label the table shows, including for an unknown state', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes();
    const table = tableRoutes();

    for (const [i, cells] of table.entries()) {
      const icon = cells['RPKI State'].firstElementChild as Element;
      expect(copied[i]['RPKI State']).toBe(await tooltipText(icon));
    }
    expect(copied[0]['RPKI State']).toBe('Valide');
    expect(copied[1]['RPKI State']).toBe('Non vérifié');
  });

  it('copies each ASN of the AS path with the name its tooltip shows', async () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes();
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
    const copied = copiedRoutes();
    const [first, second] = tableRoutes();

    const ip = within(first['Next Hop']).getByText('2001:db8::1');
    expect(copied[0]['Next Hop']).toBe(`2001:db8::1 (${await tooltipText(ip)})`);
    expect(copied[0]['Next Hop']).toBe('2001:db8::1 (64496 - Example Networks)');

    // A placeholder organisation is no enrichment: no tooltip, nothing added.
    expect(copied[1]['Next Hop']).toBe(second['Next Hop'].textContent);
    await userEvent.hover(within(second['Next Hop']).getByText('192.0.2.254'));
    await new Promise(resolve => setTimeout(resolve, 100));
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  it('copies the communities the table lists, or its no-communities label', () => {
    renderWithProviders(<BGPTable>{output}</BGPTable>, { config });
    const copied = copiedRoutes();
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
