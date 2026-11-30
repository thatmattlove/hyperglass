import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { makeConfig, renderWithProviders } from '~/__tests__/render';
import { HostnameField, LatencyField, LossField } from './traceroute-fields';

describe('LossField', () => {
  it('supports missing and numeric loss values across requeries', () => {
    const { rerender } = renderWithProviders(<LossField loss={null} />);
    expect(screen.getByText('—')).toBeInTheDocument();
    rerender(<LossField loss={25} />);
    expect(screen.getByText('25%')).toBeInTheDocument();
    rerender(<LossField loss={null} />);
    expect(screen.getByText('—')).toBeInTheDocument();
  });
});

describe('traceroute placeholders', () => {
  const config = makeConfig({
    web: { text: { tracerouteNoValue: 'n. d.', tracerouteNoRtt: 'x' } },
  });

  it('shows web.text.traceroute_no_value for a missing value (#651)', () => {
    renderWithProviders(
      <>
        <LossField loss={null} />
        <HostnameField hostname={null} />
      </>,
      { config },
    );
    expect(screen.getAllByText('n. d.')).toHaveLength(2);
  });

  it('shows web.text.traceroute_no_rtt for a probe that timed out (#651)', () => {
    renderWithProviders(<LatencyField rtt={null} />, { config });
    expect(screen.getByText('x')).toBeInTheDocument();
  });
});
