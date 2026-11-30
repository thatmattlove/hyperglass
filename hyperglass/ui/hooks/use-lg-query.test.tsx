import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { makeConfig, makeQueryClient, testConfig } from '~/__tests__/render';
import { HyperglassContext } from '~/context';
import { useFormState } from './use-form-state';
import { useLGQuery } from './use-lg-query';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { Config, FormQuery } from '~/types';

// `fetch` is replaced in every test. `useLGQuery` reads only `requestTimeout` from the
// configuration, so the hook renders with the configuration context and React Query,
// not the full provider tree.

const query: FormQuery = {
  queryLocation: 'router_one',
  queryTarget: ['2001:db8::/32'],
  queryType: '__hyperglass_juniper_bgp_route__',
  queryVariables: {},
};

const success = {
  id: 'abc123',
  output: 'route output',
  level: 'success',
  random: 'r',
  cached: false,
  runtime: 1,
  timestamp: '2026-01-01 00:00:00',
  format: 'text/plain',
  keywords: [],
} as unknown as QueryResponse;

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'content-type': 'application/json' },
    ...init,
  });
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(async () => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  await useFormState.getState().reset();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function renderQuery(
  q: FormQuery = query,
  {
    config = testConfig,
    client = makeQueryClient(),
  }: { config?: Config; client?: QueryClient } = {},
) {
  const wrapper = ({ children }: { children: React.ReactNode }): JSX.Element => (
    <HyperglassContext.Provider value={config}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </HyperglassContext.Provider>
  );
  return { ...renderHook(() => useLGQuery(q), { wrapper }), client };
}

/** The `[url, init]` of the first `fetch` call. */
function firstRequest(): [string, RequestInit] {
  return fetchMock.mock.calls[0] as [string, RequestInit];
}

describe('useLGQuery request', () => {
  it('posts the query as JSON to the query endpoint', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { result } = renderQuery({
      ...query,
      queryLocation: 'router_three',
      queryType: 'peer_communities',
      queryTarget: ['65000:1'],
      queryVariables: { vrf: 'default' },
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, init] = firstRequest();
    expect(url).toBe('/api/query');
    expect(init.method).toBe('POST');
    expect(init.mode).toBe('cors');
    expect(init.headers).toEqual({ 'content-type': 'application/json' });
    expect(init.signal).toBeInstanceOf(AbortSignal);
    expect(JSON.parse(init.body as string)).toEqual({
      queryLocation: 'router_three',
      queryTarget: ['65000:1'],
      queryType: 'peer_communities',
      queryVariables: { vrf: 'default' },
    });
  });

  it('sends empty query variables when the query has none', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { queryVariables: _, ...withoutVariables } = query;
    const { result } = renderQuery(withoutVariables as FormQuery);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(JSON.parse(firstRequest()[1].body as string).queryVariables).toEqual({});
  });

  it('caches the response under the query, without refetching', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { result, client, rerender } = renderQuery();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    rerender();
    expect(client.getQueryData(['/api/query', query])).toEqual(success);
    expect(fetchMock).toHaveBeenCalledOnce();
  });
});

describe('useLGQuery responses', () => {
  it('returns the response body on success', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(success);
    expect(result.current.error).toBeNull();
  });

  it('returns a JSON error body from the backend as data, not as an error', async () => {
    // The backend answers errors with a JSON body that has a `level`; the results view
    // reads the message from it. The hook does not look at the HTTP status.
    const body = {
      output: '192.0.2.0/24 is not allowed.',
      level: 'danger',
      keywords: ['192.0.2.0/24'],
    };
    fetchMock.mockResolvedValue(jsonResponse(body, { status: 400, statusText: 'Bad Request' }));
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(body);
  });

  it('fails with the status text when the body is not JSON', async () => {
    fetchMock.mockResolvedValue(
      new Response('<html>Bad Gateway</html>', { status: 502, statusText: 'Bad Gateway' }),
    );
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
    expect((result.current.error as Error).message).toBe('Bad Gateway');
  });

  it('fails with the network error when the request cannot be sent', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect((result.current.error as Error).message).toBe('Failed to fetch');
  });
});

describe('useLGQuery timeout', () => {
  /**
   * Answer every request with a promise that rejects when its signal aborts, as `fetch`
   * does. Capture the timer `fetchWithTimeout` starts instead of scheduling it, so the
   * test can fire it.
   */
  function captureTimeout(delay: number): { fire(): void; delays: number[] } {
    fetchMock.mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_, reject) => {
          const abort = () => reject(new DOMException('This operation was aborted', 'AbortError'));
          if (init.signal?.aborted) {
            abort();
          }
          init.signal?.addEventListener('abort', abort);
        }),
    );
    const realSetTimeout = globalThis.setTimeout;
    const delays: number[] = [];
    let timeout: (() => void) | null = null;
    vi.spyOn(globalThis, 'setTimeout').mockImplementation(((
      fn: () => void,
      ms?: number,
      ...args: unknown[]
    ) => {
      if (ms === delay) {
        delays.push(ms);
        timeout = fn;
        return 0 as unknown as ReturnType<typeof setTimeout>;
      }
      return realSetTimeout(fn, ms, ...args);
    }) as typeof setTimeout);
    return {
      delays,
      fire() {
        if (timeout === null) {
          throw new Error('No request timeout was set');
        }
        timeout();
      },
    };
  }

  it('aborts the request after the configured request timeout', async () => {
    const config = makeConfig({ requestTimeout: 7 });
    const timer = captureTimeout(7000);
    const { result } = renderQuery(query, { config });

    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
    expect(timer.delays).toEqual([7000]);
    expect(result.current.isLoading).toBe(true);

    act(() => timer.fire());

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(firstRequest()[1].signal?.aborted).toBe(true);
    // The error is the abort, whose message doesn't mention the timeout. The results view
    // maps an `AbortError` to `messages.requestTimeout` by its name (#542).
    const error = result.current.error as DOMException;
    expect(error.name).toBe('AbortError');
    expect(error.message.toLowerCase().startsWith('timeout')).toBe(false);
  });

  it('gives each request its own signal', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(success));
    const { result } = renderQuery();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.refetch();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][1].signal).not.toBe(fetchMock.mock.calls[0][1].signal);
  });
});

describe('useLGQuery timeout with a running clock', () => {
  // Fake timers that also follow the real clock, so Testing Library's `waitFor` still runs.
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('does not abort a finished request when its timeout passes', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(success));
    const { result } = renderQuery();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    act(() => {
      vi.advanceTimersByTime(testConfig.requestTimeout * 1000 + 1);
    });

    expect(firstRequest()[1].signal?.aborted).toBe(false);
  });

  it('refetches after the first request timeout has passed', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(success));
    const { result } = renderQuery();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    act(() => {
      vi.advanceTimersByTime(testConfig.requestTimeout * 1000 + 1);
    });
    await act(async () => {
      await result.current.refetch();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][1].signal.aborted).toBe(false);
    expect(result.current.isSuccess).toBe(true);
    expect(result.current.error).toBeNull();
  });
});

describe('useLGQuery with the default client options', () => {
  // A client with React Query's defaults, as the app creates in `HyperglassProvider`, not
  // the test helper's client, which turns retries off for every query. The defaults retry
  // a failed query three times, with backoff of up to 4 s between attempts, refetch a
  // query when the browser comes back online, and refetch a failed query on remount.
  let client: QueryClient;

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    client = new QueryClient();
  });

  afterEach(() => {
    client.clear();
    vi.useRealTimers();
  });

  function renderWithDefaults() {
    const { result } = renderQuery(query, { client });
    // Read `isError` now, as a component would in render: React Query re-renders only for
    // the result properties that have been read.
    expect(result.current.isError).toBe(false);
    return result;
  }

  /** Run the timers far past the request timeout and every default retry delay. */
  async function runPastRetries(): Promise<void> {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(4 * (testConfig.requestTimeout * 1000 + 30_000));
    });
  }

  it('sends a query that times out once', async () => {
    fetchMock.mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_, reject) => {
          init.signal?.addEventListener('abort', () =>
            reject(new DOMException('This operation was aborted', 'AbortError')),
          );
        }),
    );
    const result = renderWithDefaults();

    await runPastRetries();

    expect(fetchMock).toHaveBeenCalledOnce();
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect((result.current.error as DOMException).name).toBe('AbortError');
  });

  it('sends a query whose request cannot be sent once', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const result = renderWithDefaults();

    await runPastRetries();

    expect(fetchMock).toHaveBeenCalledOnce();
    await waitFor(() => expect(result.current.isError).toBe(true));
  });

  it('sends a query whose response is not JSON once', async () => {
    fetchMock.mockImplementation(
      async () =>
        new Response('<html>Bad Gateway</html>', { status: 502, statusText: 'Bad Gateway' }),
    );
    const result = renderWithDefaults();

    await runPastRetries();

    expect(fetchMock).toHaveBeenCalledOnce();
    await waitFor(() => expect(result.current.isError).toBe(true));
  });

  /** Tell React Query the browser is back online, as after a network drop. */
  async function goOnline(): Promise<void> {
    await act(async () => {
      window.dispatchEvent(new Event('online'));
      await vi.advanceTimersByTimeAsync(1_000);
    });
  }

  it('does not resend a failed query when the browser comes back online', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const result = renderWithDefaults();
    await waitFor(() => expect(result.current.isError).toBe(true));

    await goOnline();

    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it('does not resend a successful query when the browser comes back online', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { result } = renderQuery(query, { client });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await goOnline();

    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it('does not resend a failed query when its panel mounts again', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const first = renderQuery(query, { client });
    await waitFor(() => expect(first.result.current.isError).toBe(true));
    first.unmount();

    const { result } = renderQuery(query, { client });
    await runPastRetries();

    expect(fetchMock).toHaveBeenCalledOnce();
    expect(result.current.isError).toBe(true);
  });
});

describe('useLGQuery cancellation', () => {
  /** Answer every request with a promise that rejects when its signal aborts, as `fetch` does. */
  function hangUntilAborted(): void {
    fetchMock.mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_, reject) => {
          init.signal?.addEventListener('abort', () =>
            reject(new DOMException('This operation was aborted', 'AbortError')),
          );
        }),
    );
  }

  it('aborts a running request on unmount', async () => {
    hangUntilAborted();
    const { unmount } = renderQuery();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());

    unmount();

    expect(firstRequest()[1].signal?.aborted).toBe(true);
  });
});

describe('useLGQuery enrichment polling', () => {
  const pending = { ...success, enrichment: 'pending' } as unknown as QueryResponse;
  const enrichmentUrl = `/api/query/${success.id}/enrichment`;

  function enrichmentCalls(): unknown[][] {
    return fetchMock.mock.calls.filter(([url]) => url === enrichmentUrl);
  }

  /**
   * Capture the one-second poll interval instead of scheduling it, so a test runs each
   * poll itself. Testing Library's `waitFor` polls with `setInterval` too, so fake
   * timers would stop it; other intervals are passed through.
   */
  function captureInterval(): { tick(): Promise<void>; isCleared(): boolean } {
    const realSetInterval = window.setInterval;
    const realClearInterval = window.clearInterval;
    const id = 424242;
    let callback: (() => void) | null = null;
    let cleared = false;
    vi.spyOn(window, 'setInterval').mockImplementation(((
      fn: () => void,
      ms?: number,
      ...args: unknown[]
    ) => {
      if (ms === 1000) {
        callback = fn;
        cleared = false;
        return id;
      }
      return realSetInterval(fn, ms, ...args);
    }) as typeof window.setInterval);
    vi.spyOn(window, 'clearInterval').mockImplementation(
      (handle?: Parameters<typeof window.clearInterval>[0]) => {
        if (handle === id) {
          cleared = true;
          return;
        }
        realClearInterval(handle);
      },
    );
    return {
      async tick() {
        if (callback === null || cleared) {
          throw new Error('The poll interval is not running');
        }
        const run = callback;
        await act(async () => run());
      },
      isCleared: () => cleared,
    };
  }

  it('does not poll a response without pending enrichment', async () => {
    fetchMock.mockResolvedValue(jsonResponse(success));
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(enrichmentCalls()).toHaveLength(0);
  });

  it('replaces the output when the enrichment completes', async () => {
    fetchMock.mockImplementation(async (url: string) =>
      url === enrichmentUrl
        ? jsonResponse({ status: 'complete', output: 'enriched output' })
        : jsonResponse(pending),
    );
    const { result, client } = renderQuery();

    await waitFor(() => expect(result.current.data?.enrichment).toBe('complete'));
    const updated = { ...pending, enrichment: 'complete', output: 'enriched output' };
    expect(result.current.data).toEqual(updated);
    expect(client.getQueryData(['/api/query', query])).toEqual(updated);
    expect(useFormState.getState().response(query.queryLocation)).toEqual(updated);
    expect(enrichmentCalls()[0][1]).toMatchObject({ cache: 'no-store' });
  });

  it('keeps the output when the enrichment completes without one', async () => {
    fetchMock.mockImplementation(async (url: string) =>
      url === enrichmentUrl ? jsonResponse({ status: 'failed' }) : jsonResponse(pending),
    );
    const { result } = renderQuery();

    await waitFor(() => expect(result.current.data?.enrichment).toBe('failed'));
    expect(result.current.data?.output).toBe(success.output);
  });

  it('polls every second while the enrichment is pending', async () => {
    const interval = captureInterval();
    let polls = 0;
    fetchMock.mockImplementation(async (url: string) => {
      if (url !== enrichmentUrl) {
        return jsonResponse(pending);
      }
      polls += 1;
      return jsonResponse(polls < 3 ? { status: 'pending' } : { status: 'complete' });
    });
    const { result } = renderQuery();

    // The first poll runs at once, the next ones on the interval.
    await waitFor(() => expect(polls).toBe(1));
    expect(window.setInterval).toHaveBeenCalledWith(expect.any(Function), 1000);
    await interval.tick();
    await waitFor(() => expect(polls).toBe(2));
    expect(result.current.data?.enrichment).toBe('pending');

    await interval.tick();
    await waitFor(() => expect(result.current.data?.enrichment).toBe('complete'));
    // The interval stops once the enrichment is no longer pending.
    await waitFor(() => expect(interval.isCleared()).toBe(true));
    expect(polls).toBe(3);
  });

  it('stops polling when the backend no longer knows the query', async () => {
    const interval = captureInterval();
    fetchMock.mockImplementation(async (url: string) =>
      url === enrichmentUrl ? jsonResponse({ status: 'not_found' }) : jsonResponse(pending),
    );
    const { result } = renderQuery();

    await waitFor(() => expect(interval.isCleared()).toBe(true));
    expect(enrichmentCalls()).toHaveLength(1);
    expect(result.current.data?.enrichment).toBe('pending');
  });

  it('keeps polling after a failed poll response', async () => {
    const interval = captureInterval();
    let polls = 0;
    fetchMock.mockImplementation(async (url: string) => {
      if (url !== enrichmentUrl) {
        return jsonResponse(pending);
      }
      polls += 1;
      return polls === 1
        ? new Response('', { status: 503 })
        : jsonResponse({ status: 'complete', output: 'enriched output' });
    });
    const { result } = renderQuery();

    await waitFor(() => expect(polls).toBe(1));
    expect(result.current.data?.enrichment).toBe('pending');
    await interval.tick();
    await waitFor(() => expect(result.current.data?.output).toBe('enriched output'));
  });

  it('stops polling when the server has no enrichment endpoint', async () => {
    const interval = captureInterval();
    fetchMock.mockImplementation(async (url: string) =>
      url === enrichmentUrl ? new Response('', { status: 404 }) : jsonResponse(pending),
    );
    const { result } = renderQuery();

    await waitFor(() => expect(interval.isCleared()).toBe(true));
    expect(enrichmentCalls()).toHaveLength(1);
    expect(result.current.data?.enrichment).toBe('pending');
  });

  it('stops polling after two minutes of failed or pending polls', async () => {
    const interval = captureInterval();
    let polls = 0;
    fetchMock.mockImplementation(async (url: string) => {
      if (url !== enrichmentUrl) {
        return jsonResponse(pending);
      }
      polls += 1;
      return polls % 2 === 0
        ? new Response('', { status: 503 })
        : jsonResponse({ status: 'pending' });
    });
    renderQuery();

    await waitFor(() => expect(polls).toBe(1));
    for (let expected = 2; expected <= 120; expected++) {
      await interval.tick();
      await waitFor(() => expect(polls).toBe(expected));
    }
    await waitFor(() => expect(interval.isCleared()).toBe(true));
    expect(polls).toBe(120);
  });

  it('logs a poll that throws and keeps the response', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    fetchMock.mockImplementation(async (url: string) => {
      if (url === enrichmentUrl) {
        throw new TypeError('Failed to fetch');
      }
      return jsonResponse(pending);
    });
    const { result } = renderQuery();

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Failed to poll query enrichment',
        expect.objectContaining({ message: 'Failed to fetch' }),
      ),
    );
    expect(result.current.data?.enrichment).toBe('pending');
  });

  it('stops polling on unmount', async () => {
    const interval = captureInterval();
    fetchMock.mockImplementation(async (url: string) =>
      url === enrichmentUrl ? jsonResponse({ status: 'pending' }) : jsonResponse(pending),
    );
    const { unmount } = renderQuery();
    await waitFor(() => expect(enrichmentCalls()).toHaveLength(1));

    unmount();

    expect(interval.isCleared()).toBe(true);
    expect((enrichmentCalls()[0][1] as RequestInit).signal?.aborted).toBe(true);
  });
});

describe('useLGQuery forced refresh', () => {
  // Fake timers that follow the real clock, so `waitFor` still runs, with a fixed start
  // time so `refreshAt` can be compared with `Date.now()`.
  const start = new Date('2026-11-20T08:00:00Z').getTime();
  const enabled = makeConfig({ cache: { refresh: { enable: true } } });
  const disabled = makeConfig({ cache: { refresh: { enable: false } } });

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(start);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  /** The parsed JSON body of each `/api/query` request. */
  function queryBodies(): Record<string, unknown>[] {
    return fetchMock.mock.calls
      .filter(([url]) => url === '/api/query')
      .map(([, init]) => JSON.parse((init as RequestInit).body as string));
  }

  it('sends force on the next request only when refresh is enabled', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({ ...success, refresh_in: 0 }));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.requery();
    });
    // A normal refetch after the forced one, such as React Query's own, is not forced.
    await act(async () => {
      await result.current.refetch();
    });

    expect(queryBodies().map(body => body.force)).toEqual([undefined, true, undefined]);
  });

  it('does not send force when refresh is disabled', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({ ...success, refresh_in: null }));
    const { result } = renderQuery(query, { config: disabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.requery();
    });

    expect(queryBodies()).toHaveLength(2);
    expect(queryBodies().map(body => 'force' in body)).toEqual([false, false]);
  });

  it('keeps force out of the query key', async () => {
    // `back()`, `reset()` and the enrichment polling rebuild the key from the form values,
    // so a forced result must be stored under the same key as an unforced one.
    const fresh = { ...success, output: 'fresh output', refresh_in: 30 };
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, refresh_in: 0 }))
      .mockResolvedValueOnce(jsonResponse(fresh));
    const { result, client } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.requery();
    });

    const keys = client
      .getQueryCache()
      .getAll()
      .map(q => q.queryKey);
    expect(keys).toEqual([['/api/query', query]]);
    expect(client.getQueryData(['/api/query', query])).toEqual(fresh);
    await waitFor(() => expect(result.current.data).toEqual(fresh));
  });

  it('ends the cooldown refresh_in seconds after the response arrived', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({ ...success, refresh_in: 20 }));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    const arrived = result.current.dataUpdatedAt;

    expect(arrived).toBeGreaterThanOrEqual(start);
    expect(result.current.refreshAt).toBe(arrived + 20_000);
  });

  it('has no cooldown when refresh is disabled', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({ ...success, refresh_in: 20 }));
    const { result } = renderQuery(query, { config: disabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.refreshAt).toBeNull();
  });

  it('has no cooldown for a response without refresh_in', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(success));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.refreshAt).toBeNull();
  });

  it('starts no cooldown when a forced request gets an error body', async () => {
    // Error responses carry no `refresh_in`. The server may have started a cooldown for
    // the failed run, but the UI can't know how long it is: the next forced request is
    // answered from the cache with `refresh_in`, and that starts the cooldown.
    const error = { output: 'Request timed out.', level: 'danger', keywords: [] };
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, refresh_in: 0 }))
      .mockResolvedValueOnce(jsonResponse(error, { status: 504 }))
      .mockResolvedValueOnce(jsonResponse({ ...success, cached: true, refresh_in: 25 }));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.requery();
    });
    await waitFor(() => expect(result.current.data).toEqual(error));
    expect(result.current.refreshAt).toBeNull();

    await act(async () => {
      await result.current.requery();
    });
    expect(queryBodies().map(body => body.force)).toEqual([undefined, true, true]);
    await waitFor(() => expect(result.current.data?.cached).toBe(true));
    expect(result.current.refreshAt).toBe(result.current.dataUpdatedAt + 25_000);
  });

  it('tells the caller a forced request was answered from the cache', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, refresh_in: 0 }))
      .mockResolvedValueOnce(jsonResponse({ ...success, cached: true, refresh_in: 25 }));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    let outcome: unknown;
    await act(async () => {
      outcome = await result.current.requery();
    });

    await waitFor(() => expect(result.current.data?.cached).toBe(true));
    expect(outcome).toEqual({ cached: true, refreshAt: result.current.dataUpdatedAt + 25_000 });
  });

  it('tells the caller a forced request ran on the device', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, cached: true, refresh_in: 0 }))
      .mockResolvedValueOnce(jsonResponse({ ...success, cached: false, refresh_in: 30 }));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    let outcome: unknown;
    await act(async () => {
      outcome = await result.current.requery();
    });

    await waitFor(() => expect(result.current.data?.cached).toBe(false));
    expect(outcome).toEqual({ cached: false, refreshAt: result.current.dataUpdatedAt + 30_000 });
  });

  it('tells the caller a failed request has no cooldown', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, cached: true, refresh_in: 0 }))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    let outcome: unknown;
    await act(async () => {
      outcome = await result.current.requery();
    });

    expect(outcome).toEqual({ cached: false, refreshAt: null });
  });

  it('starts no cooldown when a forced request fails', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...success, refresh_in: 0 }))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'));
    const { result } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    const before = result.current.refreshAt;

    vi.advanceTimersByTime(5_000);
    await act(async () => {
      await result.current.requery();
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
    // The last response's cooldown, which had already ended, not a new one.
    expect(result.current.refreshAt).toBe(before);
    expect(result.current.refreshAt).toBeLessThanOrEqual(Date.now());
  });

  it('still applies the enrichment after a forced refresh, keeping the cooldown', async () => {
    const enrichmentUrl = `/api/query/${success.id}/enrichment`;
    let polls = 0;
    fetchMock.mockImplementation(async (url: string, init: RequestInit) => {
      if (url === enrichmentUrl) {
        polls += 1;
        return jsonResponse(
          polls < 2 ? { status: 'pending' } : { status: 'complete', output: 'enriched output' },
        );
      }
      const forced = JSON.parse(init.body as string).force === true;
      return jsonResponse(
        forced
          ? { ...success, output: 'fresh output', enrichment: 'pending', refresh_in: 30 }
          : { ...success, refresh_in: 0 },
      );
    });
    const { result, client } = renderQuery(query, { config: enabled });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    await act(async () => {
      await result.current.requery();
    });
    await waitFor(() => expect(result.current.data?.enrichment).toBe('pending'));
    const refreshAt = result.current.refreshAt;
    expect(refreshAt).toBe(result.current.dataUpdatedAt + 30_000);

    await act(async () => {
      vi.advanceTimersByTime(2_000);
    });
    await waitFor(() => expect(result.current.data?.enrichment).toBe('complete'));

    expect(result.current.data?.output).toBe('enriched output');
    expect(client.getQueryData(['/api/query', query])).toMatchObject({
      output: 'enriched output',
      enrichment: 'complete',
    });
    expect(useFormState.getState().response(query.queryLocation)?.output).toBe('enriched output');
    // The poll's update is not a new response from the server, so the cooldown stays.
    expect(result.current.refreshAt).toBe(refreshAt);
  });
});
