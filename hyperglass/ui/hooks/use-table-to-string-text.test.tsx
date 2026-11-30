/**
 * The result tables and the copied text take their headers, placeholders and labels from
 * `web.text`, so a translated configuration translates both (#651).
 */
import { renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { makeConfig, renderWithProviders, testConfig } from '~/__tests__/render';
import { TracerouteTable } from '~/components/output/traceroute-table';
import { HyperglassContext } from '~/context';
import { useTableToString } from './use-table-to-string';

import type { Config } from '~/types';

const config = makeConfig({
  parsedDataFields: [
    ['Préfixe', 'prefix', 'left'],
    ['Active', 'active', null],
    ['Prochain saut', 'next_hop', 'left'],
  ],
  web: {
    text: {
      tracerouteHop: 'Saut',
      tracerouteIpAddress: 'Adresse IP',
      tracerouteHostname: "Nom d'hôte",
      tracerouteAsn: 'SA',
      tracerouteLoss: 'Perte',
      tracerouteSent: 'Envoyés',
      tracerouteLast: 'Dernier',
      tracerouteAvg: 'Moyenne',
      tracerouteBest: 'Meilleur',
      tracerouteWorst: 'Pire',
      tracerouteNoValue: 'n. d.',
      tracerouteNoRtt: 'délai',
      copiedRoutes: 'Routes pour : {target}',
      copiedTraceroute: 'Traceroute vers {target} depuis {source}',
      copiedTimestamp: 'Horodatage : {timestamp} UTC',
      copiedActive: 'chemin actif',
      copiedFiltered: 'filtrée',
      copiedCandidate: 'candidate',
      copiedError: 'Copie impossible : {error}',
    },
  },
}) as Config;

const HEADERS = [
  'Saut',
  'Adresse IP',
  "Nom d'hôte",
  'SA',
  'Perte',
  'Envoyés',
  'Dernier',
  'Moyenne',
  'Meilleur',
  'Pire',
];

function copy(target: string, data: unknown, using: Config = config): string {
  const wrapper = ({ children }: { children: React.ReactNode }): JSX.Element => (
    <HyperglassContext.Provider value={using}>{children}</HyperglassContext.Provider>
  );
  const { result } = renderHook(() => useTableToString([target], data as QueryResponse), {
    wrapper,
  });
  return result.current();
}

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

const traceroute = {
  target: '2001:db8::ffff',
  source: 'router1',
  hops: [
    {
      ...blankHop,
      hop_number: 1,
      ip_address: '2001:db8::1',
      hostname: 'core1.example.net',
      loss_pct: 0,
      sent_count: 3,
      last_rtt: 1.04,
      avg_rtt: 1.26,
      best_rtt: 0.98,
      worst_rtt: 2.5,
      asn: '64496',
    },
    { ...blankHop, hop_number: 2 },
  ],
  max_hops: 30,
  packet_size: 60,
} as unknown as TracerouteResult;

describe('configured traceroute text', () => {
  const lines = (): string[] =>
    copy('2001:db8::ffff', { output: traceroute, timestamp: '2026-01-01 00:00:00' }).split('\n');

  it('heads the table with web.text', () => {
    renderWithProviders(<TracerouteTable>{traceroute}</TracerouteTable>, { config });
    const headers = Array.from(document.querySelectorAll('thead th')).map(th => th.textContent);
    expect(headers).toEqual(HEADERS);
  });

  it('heads the copied text with the same headers', () => {
    const copied = lines();
    expect(copied[0]).toBe('Traceroute vers 2001:db8::ffff depuis router1');
    expect(copied[1]).toBe('Horodatage : 2026-01-01 00:00:00 UTC');
    expect(copied[2]).toBe('='.repeat(copied[0].length));
    expect(copied[4].split(/\s{2,}/)).toEqual(HEADERS);
  });

  it('aligns each copied column under its header, however long', () => {
    const [, , , , header, rule, first] = lines();
    expect(rule).toBe('-'.repeat(header.length));
    for (const title of HEADERS.slice(1)) {
      const column = header.indexOf(title);
      expect(first[column - 1]).toBe(' ');
      expect(first[column]).not.toBe(' ');
    }
  });

  it('keeps the copied columns aligned after a loss wider than its header', () => {
    const lossy = {
      ...traceroute,
      hops: [{ ...traceroute.hops[0], loss_pct: 12.5 }, traceroute.hops[1]],
    } as TracerouteResult;
    // The default `Loss` header is shorter than `12.5%`.
    const copied = copy(
      '2001:db8::ffff',
      { output: lossy, timestamp: '2026-01-01 00:00:00' },
      testConfig,
    )
      .split('\n')
      .slice(4);
    const [header, , first, second] = copied;
    expect(first).toContain('12.5%');
    for (const title of ['Sent', 'Last', 'AVG', 'Best', 'Worst']) {
      const column = header.indexOf(title);
      for (const row of [first, second]) {
        expect(row[column - 1]).toBe(' ');
        expect(row[column]).not.toBe(' ');
      }
    }
  });

  it('shows and copies the configured placeholders', () => {
    renderWithProviders(<TracerouteTable>{traceroute}</TracerouteTable>, { config });
    const row = Array.from(document.querySelectorAll('tbody tr')[1].querySelectorAll('td'));
    const shown = row.map(cell => cell.textContent);
    expect(shown).toEqual(['2', ...Array(5).fill('n. d.'), ...Array(4).fill('délai')]);

    const copied = lines()[7]
      .trim()
      .split(/\s{2,}/);
    expect(copied).toEqual(shown);
  });
});

describe('configured copied route text', () => {
  const route = {
    prefix: '2001:db8::/32',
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
    rpki_state: 1,
    filtered: false,
  };
  const output = (routes: Record<string, unknown>[]) => ({
    output: { vrf: 'default', count: routes.length, routes, winning_weight: 'high' },
    timestamp: '2026-01-01 00:00:00',
  });

  it('labels the copied routes and their state with web.text', () => {
    const copied = copy(
      '2001:db8::/32',
      output([
        route,
        { ...route, active: false, filtered: true },
        { ...route, active: false, filtered: false },
      ]),
    ).split('\n');
    expect(copied.slice(0, 4)).toEqual([
      'Routes pour : 2001:db8::/32',
      'Horodatage : 2026-01-01 00:00:00 UTC',
      '  - Préfixe: 2001:db8::/32 (chemin actif)',
      '    - Prochain saut: 2001:db8::1',
    ]);
    expect(copied).toContain('  - Préfixe: 2001:db8::/32 (filtrée)');
    expect(copied).toContain('  - Préfixe: 2001:db8::/32 (candidate)');
  });

  it('copies web.text.copied_error when the output cannot be read', () => {
    const fields = [['AS Path', 'as_path', 'left']] as Config['parsedDataFields'];
    const wrapper = ({ children }: { children: React.ReactNode }): JSX.Element => (
      <HyperglassContext.Provider value={{ ...config, parsedDataFields: fields }}>
        {children}
      </HyperglassContext.Provider>
    );
    const data = output([{ ...route, as_path: undefined }]) as unknown as QueryResponse;
    const { result } = renderHook(() => useTableToString(['2001:db8::/32'], data), { wrapper });
    const original = console.error;
    console.error = () => undefined;
    try {
      expect(result.current()).toMatch(/^Copie impossible : /);
    } finally {
      console.error = original;
    }
  });
});
