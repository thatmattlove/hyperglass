import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { makeConfig, renderWithProviders } from '~/__tests__/render';
import { ASPath, Age, Communities, MonoField, NextHop, RPKIState, Weight } from './fields';

/** Tab to the only focusable element and return the tooltip element it opens. */
async function tooltipOnFocus(): Promise<HTMLElement> {
  await userEvent.tab();
  return waitFor(() => screen.getByRole('tooltip'));
}

describe('ASPath', () => {
  it('names the marker of a locally originated route with web.text.as_path_internal (#581)', () => {
    renderWithProviders(<ASPath path={[]} active={false} />, {
      config: makeConfig({ web: { text: { asPathInternal: 'Interne' } } }),
    });

    expect(screen.getByRole('img', { name: 'Interne' })).toBeInTheDocument();
    expect(screen.queryByRole('img', { name: 'Internal' })).not.toBeInTheDocument();
  });

  it('shows the marker text to keyboard users, without hover (#581)', async () => {
    renderWithProviders(<ASPath path={[]} active={false} />, {
      config: makeConfig({ web: { text: { asPathInternal: 'Interne' } } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByRole('img', { name: 'Interne' })).toHaveFocus();
    expect(tooltip).toHaveTextContent('Interne');
  });

  it('labels an ASN without an organisation with web.text.as_path_asn (#581)', async () => {
    renderWithProviders(<ASPath path={[13335]} active={false} />, {
      config: makeConfig({ web: { text: { asPathAsn: 'Système autonome {asn}' } } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByRole('link', { name: '13335' })).toHaveFocus();
    expect(tooltip).toHaveTextContent('Système autonome 13335');
  });

  it('shows a malformed web.text.as_path_asn as written instead of failing', async () => {
    renderWithProviders(<ASPath path={[13335]} active={false} />, {
      config: makeConfig({ web: { text: { asPathAsn: '{} {asn}' } } }),
    });

    expect(await tooltipOnFocus()).toHaveTextContent('{} {asn}');
  });
});

describe('Marker', () => {
  it('keeps the tooltip open when the marker is clicked or tapped (#581)', async () => {
    renderWithProviders(<ASPath path={[]} active={false} />, {
      config: makeConfig({ web: { text: { asPathInternal: 'Interne' } } }),
    });
    const marker = screen.getByRole('img', { name: 'Interne' });

    await userEvent.click(marker);

    expect(marker).toHaveFocus();
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Interne');
    // With `closeOnClick` on, the click closes it; wait out the exit animation.
    await new Promise(resolve => setTimeout(resolve, 300));
    expect(screen.getByRole('tooltip')).toHaveTextContent('Interne');
  });
});

describe('Communities', () => {
  it('names the no communities marker and shows it to keyboard users (#581)', async () => {
    renderWithProviders(<Communities communities={[]} />, {
      config: makeConfig({ web: { text: { noCommunities: 'Aucune communauté' } } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByRole('img', { name: 'Aucune communauté' })).toHaveFocus();
    expect(tooltip).toHaveTextContent('Aucune communauté');
  });

  it('names the no extended communities marker with web.text.no_ext_communities (#653)', async () => {
    renderWithProviders(<Communities communities={[]} extended />, {
      config: makeConfig({ web: { text: { noExtCommunities: 'Aucune communauté étendue' } } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByRole('img', { name: 'Aucune communauté étendue' })).toHaveFocus();
    expect(tooltip).toHaveTextContent('Aucune communauté étendue');
  });

  it('lists a repeated community once, without a duplicate React key (#654)', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    try {
      renderWithProviders(<Communities communities={['65000:1', '65000:1', '65000:2']} />);
      await userEvent.click(screen.getByRole('button'));

      const items = await screen.findAllByText(/^65000:/);
      expect(items.map(item => item.textContent)).toEqual(['65000:1', '65000:2']);
      const messages = error.mock.calls.map(call => call.map(String).join(' '));
      expect(messages.filter(message => message.includes('same key'))).toEqual([]);
    } finally {
      error.mockRestore();
    }
  });
});

describe('MonoField', () => {
  it('shows web.text.no_value for an empty value (#581)', () => {
    renderWithProviders(<MonoField v="" />, {
      config: makeConfig({ web: { text: { noValue: 'n. d.' } } }),
    });

    expect(screen.getByText('n. d.')).toBeInTheDocument();
  });

  it('shows a zero', () => {
    renderWithProviders(<MonoField v={0} />);

    expect(screen.getByText('0')).toBeInTheDocument();
  });

  it.each(['None', 'null', '  '])('shows web.text.no_value for the placeholder %j', value => {
    renderWithProviders(<MonoField v={value} />, {
      config: makeConfig({ web: { text: { noValue: 'n. d.' } } }),
    });

    expect(screen.getByText('n. d.')).toBeInTheDocument();
  });

  it('shows the given blank instead of web.text.no_value', () => {
    renderWithProviders(<MonoField v={null} blank="—" />);

    expect(screen.getByText('—')).toBeInTheDocument();
  });
});

describe('RPKIState', () => {
  it.each([7, -1])('shows the unverified label for an unknown state %d', async state => {
    const { container } = renderWithProviders(<RPKIState state={state} active={false} />, {
      config: makeConfig({ web: { text: { rpkiUnverified: 'Non vérifié' } } }),
    });

    await userEvent.hover(container.firstElementChild as Element);

    expect(await screen.findByRole('tooltip')).toHaveTextContent('Non vérifié');
  });
});

describe('NextHop', () => {
  /** Hover `element` and wait as long as a tooltip takes to open. */
  async function hoverAndSettle(element: Element): Promise<void> {
    await userEvent.hover(element);
    await act(() => new Promise(resolve => setTimeout(resolve, 0)));
  }

  it('opens its tooltip within that wait when the next hop is enriched', async () => {
    renderWithProviders(<NextHop ip="2001:db8::1" asn="AS64496" org="Example Networks" />);

    await hoverAndSettle(screen.getByText('2001:db8::1'));

    expect(screen.getByRole('tooltip')).toHaveTextContent('64496 - Example Networks');
  });

  it('shows no tooltip for a placeholder organisation', async () => {
    renderWithProviders(<NextHop ip="2001:db8::1" asn={null} org="None" />);
    const ip = screen.getByText('2001:db8::1');

    await hoverAndSettle(ip);

    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(ip).not.toHaveAttribute('aria-describedby');
  });

  it('shows web.text.no_value for a missing next hop', () => {
    renderWithProviders(<NextHop ip={null} />, {
      config: makeConfig({ web: { text: { noValue: 'n. d.' } } }),
    });

    expect(screen.getByText('n. d.')).toBeInTheDocument();
  });
});

describe('Weight', () => {
  it.each([
    ['low', 'Poids faible préféré'],
    ['high', 'Poids fort préféré'],
  ] as const)('explains a %s winning weight with web.text (#581)', async (winning, label) => {
    renderWithProviders(<Weight weight={100} winningWeight={winning} />, {
      config: makeConfig({
        web: {
          text: {
            weightLowPreferred: 'Poids faible préféré',
            weightHighPreferred: 'Poids fort préféré',
          },
        },
      }),
    });

    await userEvent.hover(screen.getByText('100'));

    expect(await screen.findByRole('tooltip')).toHaveTextContent(label);
  });
});

describe('Weight tooltip', () => {
  it('opens on keyboard focus (#605)', async () => {
    renderWithProviders(<Weight weight={100} winningWeight="high" />, {
      config: makeConfig({ web: { text: { weightHighPreferred: 'Poids fort préféré' } } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByText('100')).toHaveFocus();
    expect(tooltip).toHaveTextContent('Poids fort préféré');
  });

  it('describes the weight to screen readers while the tooltip is closed (#605)', () => {
    renderWithProviders(<Weight weight={100} winningWeight="low" />, {
      config: makeConfig({ web: { text: { weightLowPreferred: 'Poids faible préféré' } } }),
    });

    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(screen.getByText('100')).toHaveAccessibleDescription('Poids faible préféré');
  });

  it('stays open when the weight is tapped (#605)', async () => {
    renderWithProviders(<Weight weight={100} winningWeight="low" />);
    const weight = screen.getByText('100');

    await userEvent.click(weight);

    expect(weight).toHaveFocus();
    expect(await screen.findByRole('tooltip')).toBeInTheDocument();
    await new Promise(resolve => setTimeout(resolve, 300));
    expect(screen.getByRole('tooltip')).toBeInTheDocument();
  });
});

describe('Age', () => {
  // Tuesday 2026-11-24 10:00:00 UTC; the route was learned two hours before.
  const NOW = Date.UTC(2026, 10, 24, 10, 0, 0);
  const TWO_HOURS = 2 * 60 * 60;
  const ENGLISH = 'Tue, Nov 24, 2026, 08:00:00 UTC';

  beforeEach(() => {
    // Only `Date` is faked, so the tooltip's timers and user events still run. The process
    // time zone isn't UTC, so a time shown in it instead of UTC fails.
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(NOW);
    vi.stubEnv('TZ', 'Asia/Kolkata');
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it('is English by default, with a 24-hour time in UTC (#605)', async () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />);

    const tooltip = await tooltipOnFocus();

    expect(screen.getByText('2 hours')).toHaveFocus();
    expect(tooltip).toHaveTextContent(ENGLISH);
  });

  it('describes the time to screen readers while the tooltip is closed (#605)', () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />);

    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(screen.getByText('2 hours')).toHaveAccessibleDescription(ENGLISH);
  });

  it('follows web.locale for the age and the time in its tooltip (#605)', async () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />, {
      config: makeConfig({ web: { locale: 'fr' } }),
    });

    // The French dayjs locale loads on demand; English is shown until it has.
    const age = await screen.findByText('2 heures');
    const tooltip = await tooltipOnFocus();

    expect(age).toHaveFocus();
    expect(tooltip).toHaveTextContent('mar. 24 nov. 2026, 08:00:00 UTC');
  });

  it('uses the language of a region dayjs has no locale for (#605)', async () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />, {
      config: makeConfig({ web: { locale: 'de-LU' } }),
    });

    expect(await screen.findByText('2 Stunden')).toBeInTheDocument();
  });

  it('falls back to English for a language it has no translation of (#605)', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    renderWithProviders(<Age inSeconds={TWO_HOURS} />, {
      config: makeConfig({ web: { locale: 'qq' } }),
    });

    const tooltip = await tooltipOnFocus();

    expect(screen.getByText('2 hours')).toHaveFocus();
    expect(tooltip).toHaveTextContent(ENGLISH);
    vi.restoreAllMocks();
  });

  it('writes the tooltip in English when the age falls back to it (#624)', async () => {
    // dayjs has no Zulu locale, but Intl does: the tooltip mustn't be in Zulu.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    renderWithProviders(<Age inSeconds={TWO_HOURS} />, {
      config: makeConfig({ web: { locale: 'zu' } }),
    });

    await waitFor(() => expect(warn).toHaveBeenCalled());
    const tooltip = await tooltipOnFocus();

    expect(screen.getByText('2 hours')).toHaveFocus();
    expect(tooltip).toHaveTextContent(ENGLISH);
    vi.restoreAllMocks();
  });

  it('writes zh-Hant in Traditional Chinese (#624)', async () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />, {
      config: makeConfig({ web: { locale: 'zh-Hant' } }),
    });

    expect(await screen.findByText('2 小時')).toBeInTheDocument();
  });

  it('opens its tooltip when tapped and keeps it open (#605)', async () => {
    renderWithProviders(<Age inSeconds={TWO_HOURS} />);
    const age = screen.getByText('2 hours');

    await userEvent.click(age);

    expect(age).toHaveFocus();
    expect(await screen.findByRole('tooltip')).toHaveTextContent(ENGLISH);
    await new Promise(resolve => setTimeout(resolve, 300));
    expect(screen.getByRole('tooltip')).toHaveTextContent(ENGLISH);
  });

  it('is hidden when the age is unknown', () => {
    const { container } = renderWithProviders(<Age inSeconds={-1} />);

    expect(container).toHaveTextContent('');
    expect(container.querySelector('[tabindex]')).toBeNull();
  });
});
