/**
 * A route whose AS path ends in an AS_SET has no single origin AS. The backend gives it
 * `source_as` 0 and `as_set_origin: true`; the table and the copied text show it as
 * `web.text.as_set_origin` instead of AS 0, which reads as a real ASN (#727).
 */
import { renderHook, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { makeConfig, renderWithProviders } from '~/__tests__/render';
import { HyperglassContext } from '~/context';
import { useTableToString } from '~/hooks/use-table-to-string';
import { BGPTable } from './bgp-table';

import type { Config } from '~/types';

// The default fields hide the origin column; show it to check what it renders.
const config = makeConfig({
  parsedDataFields: [
    ['Prefix', 'prefix', 'left'],
    ['Origin', 'source_as', 'left'],
  ],
  web: {
    text: {
      asSetOrigin: 'Ensemble AS',
      asSetOriginTooltip: 'Le chemin AS finit par un AS_SET',
    },
  },
}) as Config;

const route: Route = {
  prefix: '192.0.2.0/24',
  active: true,
  age: 60,
  weight: 0,
  med: 0,
  local_preference: 100,
  as_path: [65000, 64999, 13335, 64512],
  as_set_origin: false,
  communities: [],
  ext_communities: [],
  next_hop: '198.51.100.1',
  source_as: 64512,
  source_rid: '',
  peer_rid: '',
  rpki_state: 3,
  filtered: false,
  next_hop_asn: null,
  next_hop_org: null,
  next_hop_country: null,
};

const asSetRoute: Route = { ...route, prefix: '203.0.113.0/24', as_set_origin: true, source_as: 0 };

function output(routes: Route[]): StructuredResponse {
  return {
    vrf: 'default',
    count: routes.length,
    routes,
    winning_weight: 'high',
    asn_organizations: {},
  };
}

function copy(routes: Route[]): string {
  const wrapper = ({ children }: { children: React.ReactNode }): JSX.Element => (
    <HyperglassContext.Provider value={config}>{children}</HyperglassContext.Provider>
  );
  const data = { output: output(routes), timestamp: '2026-01-01 00:00:00' } as QueryResponse;
  const { result } = renderHook(() => useTableToString(['192.0.2.0/24'], data), { wrapper });
  return result.current();
}

describe('origin AS of a route whose AS path ends in an AS_SET', () => {
  it('shows the AS_SET label with its tooltip text in the table, not AS 0', () => {
    const { container } = renderWithProviders(<BGPTable>{output([asSetRoute])}</BGPTable>, {
      config,
    });
    const label = screen.getByText('Ensemble AS');
    expect(label).toHaveAccessibleDescription('Le chemin AS finit par un AS_SET');
    // Keyboard users can reach the label to open its tooltip.
    expect(label).toHaveAttribute('tabindex', '0');
    const cells = Array.from(container.querySelectorAll('td'), td => td.textContent);
    expect(cells).not.toContain('0');
  });

  it('shows the origin AS of any other route as a number', () => {
    renderWithProviders(<BGPTable>{output([route])}</BGPTable>, { config });
    expect(screen.getByText('64512')).toBeInTheDocument();
    expect(screen.queryByText('Ensemble AS')).not.toBeInTheDocument();
  });

  it('copies the AS_SET label instead of AS 0', () => {
    const lines = copy([route, asSetRoute]).split('\n');
    expect(lines).toContain('    - Origin: 64512');
    expect(lines).toContain('    - Origin: Ensemble AS');
    expect(lines).not.toContain('    - Origin: 0');
  });
});
