/**
 * Shared formatting for traceroute hop values.
 *
 * Both the on-screen traceroute table and the copy-to-clipboard text use these helpers, so the
 * copied output shows the same values as the table.
 */

import { isBlankValue } from './format';

/** Shown in place of a missing ASN, IP address or hostname. */
export const TRACEROUTE_BLANK = '—';

/** Shown in place of a missing round-trip time (a probe that timed out). */
export const TRACEROUTE_NO_RTT = '*';

/** A hop's text value, or `null` when it is missing. */
function presentText(value: string | null | undefined): string | null {
  return typeof value === 'string' && !isBlankValue(value) ? value : null;
}

/**
 * Format a hop's ASN for display, without an `AS` prefix. Exchange-point hops keep the literal
 * `IXP`. Returns `null` when the ASN is missing.
 */
export function formatHopASN(asn: string | null | undefined): string | null {
  return presentText(asn);
}

/**
 * Format a hop's IP address for display, preferring `display_ip` (truncated IPv6) over
 * `ip_address`. Returns `null` when neither is set.
 */
export function formatHopIP(hop: Pick<TracerouteHop, 'display_ip' | 'ip_address'>): string | null {
  return presentText(hop.display_ip) ?? presentText(hop.ip_address);
}

/** Format a hop's hostname for display. Returns `null` when the hostname is missing. */
export function formatHopHostname(hostname: string | null | undefined): string | null {
  return presentText(hostname);
}

/** Format a round-trip time in milliseconds. Returns `null` when the RTT is missing. */
export function formatHopRTT(rtt: number | null | undefined): string | null {
  if (rtt === null || rtt === undefined) {
    return null;
  }
  return `${rtt.toFixed(1)}ms`;
}

/** Format a hop's packet loss as a percentage. Returns `null` when the loss is missing. */
export function formatHopLoss(loss: number | null | undefined): string | null {
  if (loss === null || loss === undefined) {
    return null;
  }
  return `${loss}%`;
}
