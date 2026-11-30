import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { formatAge } from './age';

describe('formatAge', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(Date.UTC(2026, 10, 4, 8, 5, 9) + 90 * 60 * 1000);
    vi.stubEnv('TZ', 'America/Toronto');
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it('shows the age and a 24-hour UTC time with the weekday (#605)', () => {
    expect(formatAge(90 * 60, 'en', 'en')).toEqual({
      relative: '2 hours',
      absolute: 'Wed, Nov 4, 2026, 08:05:09 UTC',
    });
  });

  it('keeps the 24-hour clock in a locale that uses 12 hours (#605)', () => {
    expect(formatAge(90 * 60, 'en-US', 'en').absolute).toBe('Wed, Nov 4, 2026, 08:05:09 UTC');
  });

  it('asks for English after the configured locale, not the browser default (#605)', () => {
    const format = vi.spyOn(Intl, 'DateTimeFormat');

    formatAge(60, 'qq-QQ', 'qq');

    expect(format).toHaveBeenCalledWith(
      ['qq-QQ', 'en'],
      expect.objectContaining({ timeZone: 'UTC' }),
    );
  });

  it('writes the time in English when the age fell back to English (#624)', () => {
    // dayjs has no Zulu locale; the browser's Intl does.
    expect(formatAge(90 * 60, 'zu', 'en')).toEqual({
      relative: '2 hours',
      absolute: 'Wed, Nov 4, 2026, 08:05:09 UTC',
    });
  });

  it('writes the time in English while the age is English, before its locale loads (#624)', () => {
    expect(formatAge(90 * 60, 'fr', 'en').absolute).toBe('Wed, Nov 4, 2026, 08:05:09 UTC');
  });

  it('writes the time in the configured locale once its age has loaded (#624)', () => {
    expect(formatAge(90 * 60, 'fr', 'fr').absolute).toBe('mer. 4 nov. 2026, 08:05:09 UTC');
    // The tooltip keeps the tag, even when the dayjs name isn't a prefix of it.
    expect(formatAge(90 * 60, 'zh-Hant', 'zh-tw').absolute).toBe(
      new Intl.DateTimeFormat('zh-Hant', {
        weekday: 'short',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hourCycle: 'h23',
        timeZone: 'UTC',
        timeZoneName: 'short',
      }).format(Date.UTC(2026, 10, 4, 8, 5, 9)),
    );
    expect(formatAge(90 * 60, 'zh-Hant', 'zh-tw').absolute).not.toBe(
      formatAge(90 * 60, 'zh-Hans', 'zh-cn').absolute,
    );
    // The tooltip keeps the region dayjs has no locale for.
    expect(formatAge(90 * 60, 'de-LU', 'de').absolute).toBe(
      new Intl.DateTimeFormat('de-LU', {
        weekday: 'short',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hourCycle: 'h23',
        timeZone: 'UTC',
        timeZoneName: 'short',
      }).format(Date.UTC(2026, 10, 4, 8, 5, 9)),
    );
  });
});
