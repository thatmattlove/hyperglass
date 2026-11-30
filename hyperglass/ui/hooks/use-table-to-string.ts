import { useCallback } from 'react';
import { useConfig } from '~/context';
import { isBGPStructuredOutput, isStructuredOutput, isTracerouteStructuredOutput } from '~/types';
import {
  TRACEROUTE_BLANK,
  TRACEROUTE_NO_RTT,
  formatAge,
  formatAsnOrg,
  formatCommunity,
  formatHopASN,
  formatHopHostname,
  formatHopIP,
  formatHopLoss,
  formatHopRTT,
  formatRPKIState,
  isBlankValue,
} from '~/util';
import { useDayjsLocale } from './use-dayjs-locale';

type TableToStringFormatter =
  | ((v: string) => string)
  | ((v: number) => string)
  | ((v: number[]) => string)
  | ((v: string[]) => string)
  | ((v: boolean) => string);

interface TableToStringFormatted {
  age: (v: number) => string;
  active: (v: boolean) => string;
  as_path: (v: number[]) => string;
  communities: (v: string[]) => string;
  rpki_state: (v: number) => string;
}

function formatBool(val: boolean): string {
  let fmt = '';
  if (val === true) {
    fmt = 'yes';
  } else if (val === false) {
    fmt = 'no';
  }
  return fmt;
}

/**
 * Get a function to convert table data to string, for use in the copy button component.
 */
export function useTableToString(
  target: string[],
  data: QueryResponse | undefined,
  ...deps: unknown[]
): () => string {
  const { web, parsedDataFields, messages } = useConfig();
  const dayjsLocale = useDayjsLocale(web.locale);

  /** The age as the route table shows it, followed by its tooltip's time. */
  function formatTime(val: number): string {
    const { relative, absolute } = formatAge(val, web.locale, dayjsLocale);
    return `${relative} (${absolute})`;
  }

  /** The RPKI label the route table's tooltip shows. */
  function formatRpkiState(val: number): string {
    return formatRPKIState(val, web.text);
  }

  /**
   * The AS path as the route table shows it: each ASN, named as its tooltip names it when the
   * organisation is known. A locally originated route gets the table's marker label.
   */
  function formatAsPath(
    path: number[],
    enrichments?: Record<string, { name?: string; country?: string }>,
  ): string {
    if (path.length === 0) {
      return web.text.asPathInternal;
    }
    return path
      .map(asn => formatAsnOrg(asn, enrichments?.[String(asn)]?.name) ?? String(asn))
      .join(' → ');
  }

  /** The communities as the route table lists them, or its no-communities label. */
  function formatCommunities(comms: string[]): string {
    if (comms.length === 0) {
      return web.text.noCommunities;
    }
    const commsStr = comms.map(c => `      - ${formatCommunity(c)}`);
    return `\n${commsStr.join('\n')}`;
  }

  /** A plain value as the route table shows it, with `web.text.no_value` if it's missing. */
  function formatValue(val: unknown): string {
    return isBlankValue(val) ? web.text.noValue : String(val);
  }

  const tableFormatMap = {
    age: formatTime,
    active: formatBool,
    as_path: formatAsPath,
    communities: formatCommunities,
    rpki_state: formatRpkiState,
  };

  function isFormatted(key: string): key is keyof TableToStringFormatted {
    return key in tableFormatMap;
  }

  function getFmtFunc(accessor: keyof Route): TableToStringFormatter {
    if (isFormatted(accessor)) {
      return tableFormatMap[accessor];
    }
    return formatValue;
  }

  function doFormat(target: string[], data: QueryResponse | undefined): string {
    let result = messages.noOutput;
    try {
      if (typeof data !== 'undefined' && isStructuredOutput(data)) {
        // Handle BGP data
        if (isBGPStructuredOutput(data)) {
          // Check if this is BGP data with routes
          if (!('routes' in data.output) || !Array.isArray(data.output.routes)) {
            return messages.noOutput; // Not BGP data, return early
          }

          const tableStringParts = [
            `Routes For: ${target.join(', ')}`,
            `Timestamp: ${data.timestamp} UTC`,
          ];

          // Get enrichment data if available
          const enrichments = data.output.asn_organizations || {};

          for (const route of data.output.routes) {
            for (const field of parsedDataFields) {
              const [header, accessor, align] = field;
              if (align !== null) {
                let value = route[accessor];

                // Handle fields that should be hidden when empty/not available
                if (
                  (accessor === 'source_rid' && isBlankValue(value)) ||
                  (accessor === 'age' && (isBlankValue(value) || value === -1))
                ) {
                  continue; // Skip this field entirely
                }

                // Special handling for AS path with enrichment
                if (accessor === 'as_path') {
                  value = formatAsPath(value as number[], enrichments);
                }
                // Special handling for next_hop with enrichment
                else if (accessor === 'next_hop') {
                  // The next hop's tooltip label, as the route table shows it.
                  const enrichment = formatAsnOrg(route.next_hop_asn, route.next_hop_org);
                  const ip = formatValue(value);
                  value = enrichment ? `${ip} (${enrichment})` : ip;
                } else {
                  const fmtFunc = getFmtFunc(accessor) as (v: typeof value) => string;
                  value = fmtFunc(value);
                }

                if (accessor === 'prefix') {
                  let statusSuffix = '';
                  if (route.active) {
                    statusSuffix = ' (active path)';
                  } else if (route.filtered) {
                    statusSuffix = ' (filtered)';
                  } else {
                    statusSuffix = ' (candidate)';
                  }
                  tableStringParts.push(`  - ${header}: ${value}${statusSuffix}`);
                } else {
                  tableStringParts.push(`    - ${header}: ${value}`);
                }
              }
            }
          }
          result = tableStringParts.join('\n');
        }

        // Handle Traceroute data
        else if (isTracerouteStructuredOutput(data)) {
          if (!('hops' in data.output) || !Array.isArray(data.output.hops)) {
            return messages.noOutput; // Not traceroute data, return early
          }

          // Use the same formatting as the on-screen table cells.
          const formatRTT = (rtt: number | null | undefined): string =>
            formatHopRTT(rtt) ?? TRACEROUTE_NO_RTT;

          const formatIP = (hop: TracerouteHop): string => formatHopIP(hop) ?? TRACEROUTE_BLANK;

          const formatASN = (hop: TracerouteHop): string =>
            formatHopASN(hop.asn) ?? TRACEROUTE_BLANK;

          const formatHostname = (hop: TracerouteHop): string =>
            formatHopHostname(hop.hostname) ?? TRACEROUTE_BLANK;

          const formatLoss = (hop: TracerouteHop): string =>
            formatHopLoss(hop.loss_pct) ?? TRACEROUTE_BLANK;

          const formatSent = (hop: TracerouteHop): string =>
            isBlankValue(hop.sent_count) ? TRACEROUTE_BLANK : String(hop.sent_count);

          // Create a nicely formatted text table with proper column alignment
          const header = `Traceroute to ${data.output.target} from ${data.output.source}`;
          const timestamp = `Timestamp: ${data.timestamp} UTC`;
          const separator = '='.repeat(header.length);

          // Calculate optimal column widths by examining all data
          const columnWidths = {
            hop: Math.max(3, ...data.output.hops.map(h => h.hop_number.toString().length)),
            ip: Math.max(10, ...data.output.hops.map(h => formatIP(h).length)),
            hostname: Math.max(8, ...data.output.hops.map(h => formatHostname(h).length)),
            asn: Math.max(3, ...data.output.hops.map(h => formatASN(h).length)),
            loss: 4, // "100%" is max
            sent: Math.max(4, ...data.output.hops.map(h => formatSent(h).length)),
            last: Math.max(4, ...data.output.hops.map(h => formatRTT(h.last_rtt).length)),
            avg: Math.max(3, ...data.output.hops.map(h => formatRTT(h.avg_rtt).length)),
            best: Math.max(4, ...data.output.hops.map(h => formatRTT(h.best_rtt).length)),
            worst: Math.max(5, ...data.output.hops.map(h => formatRTT(h.worst_rtt).length)),
          };

          // Create header row with proper spacing
          const headerRow = [
            'Hop'.padEnd(columnWidths.hop),
            'IP Address'.padEnd(columnWidths.ip),
            'Hostname'.padEnd(columnWidths.hostname),
            'ASN'.padEnd(columnWidths.asn),
            'Loss'.padEnd(columnWidths.loss),
            'Sent'.padEnd(columnWidths.sent),
            'Last'.padEnd(columnWidths.last),
            'AVG'.padEnd(columnWidths.avg),
            'Best'.padEnd(columnWidths.best),
            'Worst',
          ].join('  ');

          const totalWidth = headerRow.length;

          const tableLines = [header, timestamp, separator, '', headerRow, '-'.repeat(totalWidth)];

          // Format data rows with consistent column widths
          for (const hop of data.output.hops) {
            const row = [
              hop.hop_number.toString().padEnd(columnWidths.hop),
              formatIP(hop).padEnd(columnWidths.ip),
              formatHostname(hop).padEnd(columnWidths.hostname),
              formatASN(hop).padEnd(columnWidths.asn),
              formatLoss(hop).padEnd(columnWidths.loss),
              formatSent(hop).padEnd(columnWidths.sent),
              formatRTT(hop.last_rtt).padEnd(columnWidths.last),
              formatRTT(hop.avg_rtt).padEnd(columnWidths.avg),
              formatRTT(hop.best_rtt).padEnd(columnWidths.best),
              formatRTT(hop.worst_rtt),
            ].join('  ');

            tableLines.push(row);
          }

          result = tableLines.join('\n');
        }
      }
      return result;
    } catch (err) {
      console.error(err);
      let error = String(err);
      if (err instanceof Error) {
        error = err.message;
      }
      return `An error occurred while parsing the output: '${error}'`;
    }
  }
  const formatCallback = useCallback(doFormat, [target, data, doFormat]);
  return useCallback(() => formatCallback(target, data), [target, data, formatCallback, ...deps]);
}
