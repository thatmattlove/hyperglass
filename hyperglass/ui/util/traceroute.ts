/**
 * Shared formatting for traceroute hop values.
 *
 * Both the on-screen traceroute table and the copy-to-clipboard text use these helpers, so the
 * copied output shows the same values as the table. A missing value is shown as
 * `web.text.traceroute_no_value`, and a missing round-trip time (a probe that timed out) as
 * `web.text.traceroute_no_rtt`.
 */

import { isBlankValue } from './format';

import type { Config, TracerouteTableColumn } from '~/types';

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

/**
 * The traceroute table's columns, headed by their `web.text` labels. The copy-to-clipboard text
 * uses the same headers.
 */
export function tracerouteColumns(text: Config['web']['text']): TracerouteTableColumn[] {
  return [
    { Header: text.tracerouteHop, accessor: 'hop_number', align: 'center', hidden: false },
    { Header: text.tracerouteIpAddress, accessor: 'ip_address', align: 'left', hidden: false },
    { Header: text.tracerouteHostname, accessor: 'hostname', align: 'left', hidden: false },
    { Header: text.tracerouteAsn, accessor: 'asn', align: 'center', hidden: false },
    { Header: text.tracerouteLoss, accessor: 'loss_pct', align: 'center', hidden: false },
    { Header: text.tracerouteSent, accessor: 'sent_count', align: 'center', hidden: false },
    { Header: text.tracerouteLast, accessor: 'last_rtt', align: 'right', hidden: false },
    { Header: text.tracerouteAvg, accessor: 'avg_rtt', align: 'right', hidden: false },
    { Header: text.tracerouteBest, accessor: 'best_rtt', align: 'right', hidden: false },
    { Header: text.tracerouteWorst, accessor: 'worst_rtt', align: 'right', hidden: false },
  ];
}
