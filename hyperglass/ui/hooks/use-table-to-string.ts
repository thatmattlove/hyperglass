import { useCallback } from 'react';
import { useConfig } from '~/context';
import { isBGPStructuredOutput, isStructuredOutput, isTracerouteStructuredOutput } from '~/types';
import {
  formatAge,
  formatAsnOrg,
  formatCommunity,
  formatHopASN,
  formatHopHostname,
  formatHopIP,
  formatHopLoss,
  formatHopRTT,
  formatRPKIState,
  formatText,
  isBlankValue,
  tracerouteColumns,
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
  ext_communities: (v: string[] | null | undefined) => string;
  rpki_state: (v: number) => string;
}

// Only formats the `active` field, which the backend always hides (`parsed_data_fields`), and
// the copied text leaves hidden fields out, so this text is never shown and isn't configurable.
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

  /** The extended communities as the route table lists them, or its no-extended-communities label. */
  function formatExtCommunities(comms: string[] | null | undefined): string {
    if (!comms || comms.length === 0) {
      return web.text.noExtCommunities;
    }
    return formatCommunities(comms);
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
    ext_communities: formatExtCommunities,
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
          const tableStringParts = [
            formatText(web.text.copiedRoutes, { target: target.join(', ') }),
            formatText(web.text.copiedTimestamp, { timestamp: data.timestamp }),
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
                // A route whose AS path ends in an AS_SET has no single origin AS.
                else if (accessor === 'source_as' && route.as_set_origin === true) {
                  value = web.text.asSetOrigin;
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
                  let status = web.text.copiedCandidate;
                  if (route.active) {
                    status = web.text.copiedActive;
                  } else if (route.filtered) {
                    status = web.text.copiedFiltered;
                  }
                  tableStringParts.push(`  - ${header}: ${value} (${status})`);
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
          // Use the same formatting and placeholders as the on-screen table cells.
          const blank = web.text.tracerouteNoValue;
          const formatRTT = (rtt: number | null | undefined): string =>
            formatHopRTT(rtt) ?? web.text.tracerouteNoRtt;

          const formatIP = (hop: TracerouteHop): string => formatHopIP(hop) ?? blank;

          const formatASN = (hop: TracerouteHop): string => formatHopASN(hop.asn) ?? blank;

          const formatHostname = (hop: TracerouteHop): string =>
            formatHopHostname(hop.hostname) ?? blank;

          const formatLoss = (hop: TracerouteHop): string => formatHopLoss(hop.loss_pct) ?? blank;

          const formatSent = (hop: TracerouteHop): string =>
            isBlankValue(hop.sent_count) ? blank : String(hop.sent_count);

          // Create a nicely formatted text table with proper column alignment
          const header = formatText(web.text.copiedTraceroute, {
            target: data.output.target,
            source: data.output.source,
          });
          const timestamp = formatText(web.text.copiedTimestamp, { timestamp: data.timestamp });
          const separator = '='.repeat(header.length);

          // The table's headers, in its column order.
          const [hop, ip, hostname, asn, loss, sent, last, avg, best, worst] = tracerouteColumns(
            web.text,
          ).map(column => String(column.Header));

          // Each column is as wide as its header or its widest value.
          const width = (title: string, values: string[]): number =>
            Math.max(title.length, ...values.map(v => v.length));
          const { hops } = data.output;
          const columnWidths = {
            hop: width(
              hop,
              hops.map(h => h.hop_number.toString()),
            ),
            ip: width(ip, hops.map(formatIP)),
            hostname: width(hostname, hops.map(formatHostname)),
            asn: width(asn, hops.map(formatASN)),
            loss: width(loss, hops.map(formatLoss)),
            sent: width(sent, hops.map(formatSent)),
            last: width(
              last,
              hops.map(h => formatRTT(h.last_rtt)),
            ),
            avg: width(
              avg,
              hops.map(h => formatRTT(h.avg_rtt)),
            ),
            best: width(
              best,
              hops.map(h => formatRTT(h.best_rtt)),
            ),
          };

          // Create header row with proper spacing
          const headerRow = [
            hop.padEnd(columnWidths.hop),
            ip.padEnd(columnWidths.ip),
            hostname.padEnd(columnWidths.hostname),
            asn.padEnd(columnWidths.asn),
            loss.padEnd(columnWidths.loss),
            sent.padEnd(columnWidths.sent),
            last.padEnd(columnWidths.last),
            avg.padEnd(columnWidths.avg),
            best.padEnd(columnWidths.best),
            worst,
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
      return formatText(web.text.copiedError, { error });
    }
  }
  const formatCallback = useCallback(doFormat, [target, data, doFormat]);
  return useCallback(() => formatCallback(target, data), [target, data, formatCallback, ...deps]);
}
