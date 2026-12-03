import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  HISTORY_KEY,
  historyPrefill,
  isHistoryEntry,
  useHistoryView,
  useQueryHistory,
} from './use-query-history';

import type { Device, Directive } from '~/types';
import type { HistoryEntry, RecordInput } from './use-query-history';

function response(overrides: Partial<QueryResponse> = {}): QueryResponse {
  return {
    id: 'c0ffee',
    random: 'r4nd0m',
    cached: false,
    runtime: 2,
    level: 'success',
    timestamp: '2026-11-20 08:00:00',
    keywords: [],
    output: 'show route 2001:db8::/32',
    format: 'text/plain',
    enrichment: 'complete',
    ...overrides,
  };
}

function input(overrides: Partial<RecordInput> = {}): RecordInput {
  return {
    submissionId: 's1',
    query: {
      queryLocation: ['router_one', 'router_two'],
      queryType: '__hyperglass_juniper_bgp_route__',
      queryTypeName: 'BGP Route',
      queryTarget: ['2001:db8::/32'],
      queryVariables: {},
    },
    labels: {
      locations: ['Router One', 'Router Two'],
      type: 'BGP Route',
      target: '2001:db8::/32',
      variables: [],
    },
    deviceId: 'router_one',
    result: { name: 'Router One', queryId: 'c0ffee', data: response() },
    retain: true,
    ...overrides,
  };
}

function entry(id: string, savedAt = 0): HistoryEntry {
  const { query, labels, deviceId, result } = input();
  return { id, savedAt, query, labels, results: { [deviceId]: result } };
}

function stored(): { state: { entries: HistoryEntry[] }; version: number } {
  return JSON.parse(localStorage.getItem(HISTORY_KEY) as string);
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-11-21T10:00:00Z'));
});

afterEach(() => {
  useQueryHistory.setState({ entries: [] });
  useHistoryView.setState({ openId: null, returnFocusId: null, pending: null });
  localStorage.clear();
  vi.useRealTimers();
});

describe('useQueryHistory', () => {
  it('records a submission as an entry, with the time it was saved', () => {
    useQueryHistory.getState().record(input(), 10);

    const { query, labels, result } = input();
    expect(useQueryHistory.getState().entries).toEqual([
      {
        id: 's1',
        savedAt: Date.parse('2026-11-21T10:00:00Z'),
        query,
        labels,
        results: { router_one: result },
      },
    ]);
  });

  it('adds the newest entry first', () => {
    const { record } = useQueryHistory.getState();
    record(input({ submissionId: 'a' }), 10);
    record(input({ submissionId: 'b' }), 10);

    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['b', 'a']);
  });

  it('adds the other locations of a submission to its entry', () => {
    const { record } = useQueryHistory.getState();
    record(input(), 10);
    record(input({ submissionId: 'later' }), 10);
    vi.setSystemTime(new Date('2026-11-21T10:05:00Z'));
    const two = { name: 'Router Two', queryId: 'beef', data: response({ id: 'beef' }) };
    record(input({ deviceId: 'router_two', result: two }), 10);

    const { entries } = useQueryHistory.getState();
    expect(entries.map(e => e.id)).toEqual(['later', 's1']);
    expect(entries[1].results).toEqual({ router_one: input().result, router_two: two });
    // The entry keeps its time and place.
    expect(entries[1].savedAt).toBe(Date.parse('2026-11-21T10:00:00Z'));
  });

  it('updates a location response, as enrichment does', () => {
    const { record } = useQueryHistory.getState();
    record(input(), 10);
    const enriched = response({ output: 'enriched', enrichment: 'complete' });
    record(input({ result: { name: 'Router One', queryId: 'c0ffee', data: enriched } }), 10);

    const { entries } = useQueryHistory.getState();
    expect(entries).toHaveLength(1);
    expect(entries[0].results.router_one.data.output).toBe('enriched');
  });

  it('keeps at most `limit` entries, dropping the oldest', () => {
    const { record } = useQueryHistory.getState();
    for (const id of ['a', 'b', 'c', 'd']) {
      record(input({ submissionId: id }), 3);
    }

    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['d', 'c', 'b']);
  });

  it('prunes the entries beyond a lower limit', () => {
    useQueryHistory.setState({ entries: [entry('c'), entry('b'), entry('a')] });

    useQueryHistory.getState().prune(2);

    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['c', 'b']);
  });

  it('deletes an entry', () => {
    useQueryHistory.setState({ entries: [entry('b'), entry('a')] });

    useQueryHistory.getState().remove('b');

    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['a']);
    expect(stored().state.entries.map(e => e.id)).toEqual(['a']);
  });

  it('clears every entry', () => {
    useQueryHistory.setState({ entries: [entry('b'), entry('a')] });

    useQueryHistory.getState().clear();

    expect(useQueryHistory.getState().entries).toEqual([]);
    expect(stored().state.entries).toEqual([]);
  });

  it('opens and closes an entry, and remembers it to return focus to', () => {
    useQueryHistory.setState({ entries: [entry('a')] });
    const { open, close } = useHistoryView.getState();

    open('a');
    expect(useHistoryView.getState().openId).toBe('a');
    close();
    expect(useHistoryView.getState().openId).toBeNull();
    expect(useHistoryView.getState().takeReturnFocus()).toBe('a');
    expect(useHistoryView.getState().takeReturnFocus()).toBeNull();
  });

  it('opens and closes an entry without writing to storage', () => {
    useQueryHistory.getState().record(input(), 10);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const removeItem = vi.spyOn(Storage.prototype, 'removeItem');

    useHistoryView.getState().open('s1');
    useHistoryView.getState().close();

    expect(setItem).not.toHaveBeenCalled();
    expect(removeItem).not.toHaveBeenCalled();
  });

  it.each([
    ['deleting it', () => useQueryHistory.getState().remove('a')],
    ['clearing the history', () => useQueryHistory.getState().clear()],
  ])('closes the opened entry when %s', (_, act) => {
    useQueryHistory.setState({ entries: [entry('a')] });
    useHistoryView.getState().open('a');

    act();

    expect(useHistoryView.getState().openId).toBeNull();
  });

  it(`stores the entries under ${HISTORY_KEY}, version 1`, () => {
    useQueryHistory.getState().record(input(), 10);
    useHistoryView.getState().open('s1');

    expect(stored()).toEqual({
      state: { entries: useQueryHistory.getState().entries },
      version: 1,
    });
  });

  it('keeps the newest entry when storage is full', () => {
    const full = new DOMException('The quota has been exceeded.', 'QuotaExceededError');
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw full;
    });
    const { record } = useQueryHistory.getState();
    record(input({ submissionId: 'a' }), 10);
    record(input({ submissionId: 'b' }), 10);
    setItem.mockRestore();

    // What is shown is what could be stored, plus the newest entry.
    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['b']);
  });

  it('drops the oldest stored entries when storage is full', () => {
    const { record } = useQueryHistory.getState();
    record(input({ submissionId: 'a' }), 10);
    const capacity = (localStorage.getItem(HISTORY_KEY) as string).length;
    const { setItem } = Storage.prototype;
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function (this: Storage, key, value) {
      if (value.length > capacity) {
        throw new DOMException('The quota has been exceeded.', 'QuotaExceededError');
      }
      setItem.call(this, key, value);
    });

    record(input({ submissionId: 'b' }), 10);
    vi.restoreAllMocks();

    expect(stored().state.entries.map(e => e.id)).toEqual(['b']);
    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['b', 'a']);
  });

  it('does not save a response the history could not show', () => {
    const { record } = useQueryHistory.getState();
    const bad = response({ format: 'application/json', output: 'not a table' });
    record(input({ result: { name: 'Router One', queryId: 'c0ffee', data: bad } }), 10);

    expect(useQueryHistory.getState().entries).toEqual([]);
    expect(localStorage.getItem(HISTORY_KEY)).toBeNull();
  });

  it("keeps every location's response of a query in memory when not even it fits in storage", () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError');
    });
    const { record } = useQueryHistory.getState();
    record(input(), 10);
    const two = { name: 'Router Two', queryId: 'beef', data: response({ id: 'beef' }) };
    record(input({ deviceId: 'router_two', result: two }), 10);
    vi.restoreAllMocks();

    const { entries } = useQueryHistory.getState();
    expect(entries.map(e => e.id)).toEqual(['s1']);
    expect(Object.keys(entries[0].results)).toEqual(['router_one', 'router_two']);
  });

  it('works without storage when using it throws', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The operation is insecure.', 'SecurityError');
    });

    useQueryHistory.getState().record(input(), 10);

    expect(useQueryHistory.getState().entries.map(e => e.id)).toEqual(['s1']);
    vi.restoreAllMocks();
  });
});

/** An entry whose one response has `data` changed. */
function withData(data: Record<string, unknown>): unknown {
  const value = entry('a');
  const result = value.results.router_one;
  return { ...value, results: { router_one: { ...result, data: { ...result.data, ...data } } } };
}

describe('isHistoryEntry', () => {
  it('accepts an entry', () => {
    expect(isHistoryEntry(entry('a'))).toBe(true);
  });

  it.each([
    ['BGP routes', { routes: [{ prefix: '2001:db8::/32' }] }],
    ['traceroute hops', { hops: [{ hop_number: 1 }] }],
  ])('accepts structured output with %s', (_, output) => {
    expect(isHistoryEntry(withData({ format: 'application/json', output }))).toBe(true);
  });

  it.each([
    ['null', null],
    ['an entry without results', { ...entry('a'), results: {} }],
    ['an entry with a malformed result', { ...entry('a'), results: { r: { name: 'R' } } }],
    ['an entry without a time', { ...entry('a'), savedAt: 'yesterday' }],
    ['an entry with a time out of range', { ...entry('a'), savedAt: 1e20 }],
    ['an entry without its query', { ...entry('a'), query: undefined }],
    [
      'an entry with a malformed variable',
      { ...entry('a'), query: { ...entry('a').query, queryVariables: { vrf: 1 } } },
    ],
    ['an entry without labels', { ...entry('a'), labels: null }],
    ['a response whose output is a number', withData({ output: 42 })],
    ['a response that is not a success', withData({ level: 'danger' })],
    ['an error response', withData({ level: 'error' })],
    ['text output given as an object', withData({ output: { routes: [] } })],
    [
      'structured output without routes or hops',
      withData({ format: 'application/json', output: {} }),
    ],
    [
      'structured output whose routes are not a list',
      withData({ format: 'application/json', output: { routes: 'x' } }),
    ],
    [
      'structured output whose hops are not a list',
      withData({ format: 'application/json', output: { hops: { 1: {} } } }),
    ],
    [
      'structured output with a route that is not an object',
      withData({ format: 'application/json', output: { routes: [1] } }),
    ],
    ['structured output given as text', withData({ format: 'application/json', output: 'x' })],
    ['an unknown format', withData({ format: 'text/html' })],
  ])('rejects %s', (_, value) => {
    expect(isHistoryEntry(value)).toBe(false);
  });
});

describe('useQueryHistory rehydration', () => {
  // The store reads storage when it is created, at import, so each test seeds storage
  // first and then imports a fresh copy of the module.
  async function freshStore() {
    vi.resetModules();
    return (await import('./use-query-history')).useQueryHistory;
  }

  it('reads the stored entries', async () => {
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({ state: { entries: [entry('b'), entry('a')] }, version: 1 }),
    );

    const store = await freshStore();

    expect(store.getState().entries).toEqual([entry('b'), entry('a')]);
  });

  it('leaves out stored entries that are malformed', async () => {
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({ state: { entries: [entry('b'), { id: 'x' }, 'y'] }, version: 1 }),
    );

    const store = await freshStore();

    expect(store.getState().entries).toEqual([entry('b')]);
    // Stored again with only what can be shown, and deleted.
    expect(stored()).toEqual({ state: { entries: [entry('b')] }, version: 1 });
  });

  it('removes a stored value with nothing it can read', async () => {
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({ state: { entries: [{ id: 'x' }, withData({ output: 42 })] }, version: 1 }),
    );

    const store = await freshStore();

    expect(store.getState().entries).toEqual([]);
    expect(localStorage.getItem(HISTORY_KEY)).toBeNull();
  });

  it('leaves out stored entries that the result view could not render', async () => {
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({
        state: {
          entries: [
            entry('b'),
            withData({ output: 42 }),
            withData({ format: 'application/json', output: { routes: 'x' } }),
          ],
        },
        version: 1,
      }),
    );

    const store = await freshStore();

    expect(store.getState().entries).toEqual([entry('b')]);
  });

  it('does not read history stored by another version, and removes it', async () => {
    const newer = JSON.stringify({ state: { entries: [entry('b')], other: 1 }, version: 2 });
    localStorage.setItem(HISTORY_KEY, newer);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);

    const store = await freshStore();

    expect(store.getState().entries).toEqual([]);
    // The visitor couldn't see or delete it.
    expect(localStorage.getItem(HISTORY_KEY)).toBeNull();
  });

  it('starts empty when the stored value is not JSON, and removes it', async () => {
    localStorage.setItem(HISTORY_KEY, '{');

    const store = await freshStore();

    expect(store.getState().entries).toEqual([]);
    expect(localStorage.getItem(HISTORY_KEY)).toBeNull();
  });

  it('leaves a readable stored value as it is', async () => {
    const value = JSON.stringify({ state: { entries: [entry('b')] }, version: 1 });
    localStorage.setItem(HISTORY_KEY, value);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');

    await freshStore();

    expect(setItem).not.toHaveBeenCalled();
    expect(localStorage.getItem(HISTORY_KEY)).toBe(value);
  });

  it("does not read hyperglass-ng's history", async () => {
    localStorage.setItem(
      'hyperglass.queryHistory',
      JSON.stringify({ state: { entries: [entry('old')] }, version: 1 }),
    );

    const store = await freshStore();

    expect(store.getState().entries).toEqual([]);
  });
});

// hyperglass-ng kept its history, targets and output, under another key, which this
// version doesn't read: visitors couldn't see or delete it. It is deleted, not migrated.
describe("useQueryHistory and hyperglass-ng's history", () => {
  const FORK_KEY = 'hyperglass.queryHistory';
  const forkHistory = JSON.stringify({ state: { entries: [entry('old')] }, version: 0 });

  async function load() {
    vi.resetModules();
    return (await import('./use-query-history')).useQueryHistory;
  }

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('deletes it when the page loads', async () => {
    localStorage.setItem(FORK_KEY, forkHistory);

    await load();

    expect(localStorage.getItem(FORK_KEY)).toBeNull();
  });

  it('leaves the other keys alone', async () => {
    const current = JSON.stringify({ state: { entries: [entry('b')] }, version: 1 });
    const greeting = JSON.stringify({ state: { ack: true }, version: 0 });
    localStorage.setItem(FORK_KEY, forkHistory);
    localStorage.setItem(HISTORY_KEY, current);
    localStorage.setItem('hyperglass-greeting', greeting);
    localStorage.setItem('chakra-ui-color-mode', 'dark');

    const store = await load();

    expect(Object.fromEntries(Object.entries(localStorage))).toEqual({
      [HISTORY_KEY]: current,
      'hyperglass-greeting': greeting,
      'chakra-ui-color-mode': 'dark',
    });
    expect(store.getState().entries).toEqual([entry('b')]);
  });

  it.each([
    [
      'deleting from storage throws',
      () =>
        vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
          throw new DOMException('The operation is insecure.', 'SecurityError');
        }),
    ],
    [
      'the browser does not allow storage',
      () =>
        vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
          throw new DOMException('The operation is insecure.', 'SecurityError');
        }),
    ],
  ])('loads when %s', async (_, block) => {
    localStorage.setItem(FORK_KEY, forkHistory);
    block();

    const store = await load();

    expect(store.getState().entries).toEqual([]);
  });
});

describe('useQueryHistory across tabs', () => {
  // Each tab has its own store over the same storage: two copies of the module.
  async function tab() {
    vi.resetModules();
    return (await import('./use-query-history')).useQueryHistory;
  }

  beforeEach(() => {
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({ state: { entries: [entry('b'), entry('a')] }, version: 1 }),
    );
  });

  it.each([
    ['Clear all', (store: typeof useQueryHistory) => store.getState().clear(), ['c']],
    ['a deletion', (store: typeof useQueryHistory) => store.getState().remove('b'), ['c', 'a']],
  ])('does not undo %s in another tab when saving a query', async (_, change, expected) => {
    const one = await tab();
    const two = await tab();

    change(one);
    two.getState().record(input({ submissionId: 'c' }), 10);

    expect(stored().state.entries.map(e => e.id)).toEqual(expected);
    expect(two.getState().entries.map(e => e.id)).toEqual(expected);
  });

  it('does not undo a deletion in another tab when deleting', async () => {
    const one = await tab();
    const two = await tab();

    one.getState().remove('b');
    two.getState().remove('a');

    expect(stored().state.entries).toEqual([]);
  });

  it('shows the changes another tab stores', async () => {
    const one = await tab();
    const two = await tab();
    one.getState().clear();
    expect(two.getState().entries).toHaveLength(2);

    window.dispatchEvent(new StorageEvent('storage', { key: HISTORY_KEY }));

    expect(two.getState().entries).toEqual([]);
  });

  it.each([
    ['removes the key', () => localStorage.removeItem(HISTORY_KEY), HISTORY_KEY],
    ['clears the whole storage', () => localStorage.clear(), null],
    [
      'stores a value that is not JSON',
      () => localStorage.setItem(HISTORY_KEY, '{broken'),
      HISTORY_KEY,
    ],
  ])('shows no entries when another tab %s', async (_, change, key) => {
    const two = await tab();
    expect(two.getState().entries).toHaveLength(2);

    change();
    window.dispatchEvent(new StorageEvent('storage', { key }));

    expect(two.getState().entries).toEqual([]);
  });

  it('does not remove a value another tab stores under another version', async () => {
    const two = await tab();
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const newer = JSON.stringify({ state: { entries: [entry('b')] }, version: 2 });

    localStorage.setItem(HISTORY_KEY, newer);
    window.dispatchEvent(new StorageEvent('storage', { key: HISTORY_KEY }));

    expect(two.getState().entries).toEqual([]);
    expect(localStorage.getItem(HISTORY_KEY)).toBe(newer);
  });

  it('does not read entries another tab stored under another version when saving', async () => {
    const two = await tab();
    localStorage.setItem(
      HISTORY_KEY,
      JSON.stringify({ state: { entries: [entry('newer')] }, version: 2 }),
    );

    two.getState().record(input({ submissionId: 'c' }), 10);

    expect(stored()).toEqual({ state: { entries: two.getState().entries }, version: 1 });
    expect(two.getState().entries.map(e => e.id)).toEqual(['c']);
  });

  it('ignores changes to other keys', async () => {
    const one = await tab();
    const two = await tab();
    one.getState().clear();

    window.dispatchEvent(new StorageEvent('storage', { key: 'hyperglass-greeting' }));

    expect(two.getState().entries).toHaveLength(2);
  });
});

// A directive with `retain: false` keeps its results out of the history (#558).
describe('useQueryHistory retain', () => {
  const two = { name: 'Router Two', queryId: 'beef', data: response({ id: 'beef' }) };

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('saves nothing for a location whose directive does not retain its results', () => {
    useQueryHistory.getState().record(input({ retain: false }), 10);

    expect(useQueryHistory.getState().entries).toEqual([]);
    expect(localStorage.getItem(HISTORY_KEY)).toBeNull();
  });

  it('saves only the locations whose directive retains their results', () => {
    const { record } = useQueryHistory.getState();
    record(input({ retain: false }), 10);
    record(input({ deviceId: 'router_two', result: two }), 10);

    const { entries } = useQueryHistory.getState();
    expect(entries.map(e => e.id)).toEqual(['s1']);
    expect(Object.keys(entries[0].results)).toEqual(['router_two']);
    expect(stored().state.entries).toEqual(entries);
  });

  it('does not replace a saved response with one it may not keep', () => {
    const { record } = useQueryHistory.getState();
    record(input(), 10);
    const later = { name: 'Router One', queryId: 'later', data: response({ id: 'later' }) };
    record(input({ result: later, retain: false }), 10);

    expect(useQueryHistory.getState().entries[0].results.router_one.queryId).toBe('c0ffee');
  });

  describe('dropUnretained', () => {
    function seed(): void {
      const { record } = useQueryHistory.getState();
      record(input({ submissionId: 'mixed' }), 10);
      record(input({ submissionId: 'mixed', deviceId: 'router_two', result: two }), 10);
      record(input({ submissionId: 'only-one' }), 10);
      record(input({ submissionId: 'only-two', deviceId: 'router_two', result: two }), 10);
    }

    it("drops the results a location's directive no longer retains, and entries left empty", () => {
      seed();

      useQueryHistory.getState().dropUnretained((_, deviceId) => deviceId !== 'router_one');

      const { entries } = useQueryHistory.getState();
      expect(entries.map(e => e.id)).toEqual(['only-two', 'mixed']);
      expect(entries.map(e => Object.keys(e.results))).toEqual([['router_two'], ['router_two']]);
      expect(stored().state.entries).toEqual(entries);
    });

    it('passes the query each result was saved with', () => {
      seed();
      const retains = vi.fn(() => true);

      useQueryHistory.getState().dropUnretained(retains);

      expect(retains).toHaveBeenCalledWith(input().query, 'router_two');
    });

    it('removes the stored history when nothing is left', () => {
      useQueryHistory.getState().record(input(), 10);

      useQueryHistory.getState().dropUnretained(() => false);

      expect(useQueryHistory.getState().entries).toEqual([]);
      expect(stored().state.entries).toEqual([]);
    });

    it('starts from the stored entries, so one another tab deleted does not come back', () => {
      const { record } = useQueryHistory.getState();
      record(input({ submissionId: 'a' }), 10);
      record(input({ submissionId: 'a', deviceId: 'router_two', result: two }), 10);
      record(input({ submissionId: 'b' }), 10);
      // Another tab deleted 'b'; this tab hasn't seen the change yet.
      const value = stored();
      value.state.entries = value.state.entries.filter(e => e.id !== 'b');
      localStorage.setItem(HISTORY_KEY, JSON.stringify(value));

      useQueryHistory.getState().dropUnretained((_, deviceId) => deviceId !== 'router_two');

      const { entries } = useQueryHistory.getState();
      expect(entries.map(e => e.id)).toEqual(['a']);
      expect(Object.keys(entries[0].results)).toEqual(['router_one']);
    });

    it('does not write to storage when every result is retained', () => {
      seed();
      const setItem = vi.spyOn(Storage.prototype, 'setItem');

      useQueryHistory.getState().dropUnretained(() => true);

      expect(setItem).not.toHaveBeenCalled();
      expect(useQueryHistory.getState().entries).toHaveLength(3);
    });
  });
});

describe('useHistoryView reuse', () => {
  it('keeps the query to reuse until the form takes it, once', () => {
    const saved = entry('a');
    useHistoryView.getState().reuse(saved, 'rerun');

    expect(useHistoryView.getState().takeReuse()).toEqual({
      query: saved.query,
      locations: saved.labels.locations,
      mode: 'rerun',
    });
    expect(useHistoryView.getState().takeReuse()).toBeNull();
  });

  it('does not return focus to the Open button of an entry closed to be reused', () => {
    const { open, close, reuse } = useHistoryView.getState();
    open('a');
    reuse(entry('a'), 'newTarget');
    close();

    expect(useHistoryView.getState().openId).toBeNull();
    expect(useHistoryView.getState().takeReturnFocus()).toBeNull();
  });
});

describe('historyPrefill', () => {
  const directive = (id: string, name: string) => ({ id, name }) as Directive;
  const devices: Record<string, Device> = {
    juniper: {
      id: 'juniper',
      directives: [directive('__juniper_bgp_route__', 'BGP Route')],
    } as Device,
    arista: {
      id: 'arista',
      directives: [directive('__arista_bgp_route__', 'BGP Route')],
    } as Device,
  };
  const getDevice = (id: string): Device | null => devices[id] ?? null;
  const query = {
    queryLocation: ['juniper', 'arista'],
    queryType: '__juniper_bgp_route__',
    queryTypeName: 'BGP Route',
    queryTarget: ['2001:db8::/32'],
    queryVariables: { vrf: 'customer' },
  };

  it('keeps the query type ID while a location still has it', () => {
    expect(historyPrefill(query, getDevice)).toEqual({
      queryLocation: ['juniper', 'arista'],
      queryType: '__juniper_bgp_route__',
      queryTarget: ['2001:db8::/32'],
      queryVariables: { vrf: 'customer' },
    });
  });

  it('uses the query type name once no location has its ID', () => {
    expect(historyPrefill({ ...query, queryLocation: ['arista'] }, getDevice).queryType).toBe(
      'BGP Route',
    );
    expect(historyPrefill({ ...query, queryType: 'old_id' }, getDevice).queryType).toBe(
      'BGP Route',
    );
  });

  it('keeps every target: the form takes several only for a query type that does', () => {
    expect(historyPrefill({ ...query, queryTarget: [] }, getDevice).queryTarget).toEqual([]);
    expect(historyPrefill({ ...query, queryTarget: ['a', 'b'] }, getDevice).queryTarget).toEqual([
      'a',
      'b',
    ]);
  });
});
