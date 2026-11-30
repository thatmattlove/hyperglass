import { MonoField } from './fields';
import { ASNField, HostnameField, LatencyField, LossField } from './traceroute-fields';

import { useConfig } from '~/context';
import { formatHopIP } from '~/util';

import type { TracerouteCellRenderProps } from '~/types';

interface TracerouteCellProps {
  data: TracerouteCellRenderProps;
  rawData: TracerouteResult;
}

export const TracerouteCell = (props: TracerouteCellProps): JSX.Element => {
  const { data, rawData } = props;
  const { web } = useConfig();
  const cellId = data.column.id as keyof TracerouteHop;

  // For IP address field, prefer display_ip if available (for truncated IPv6). Shared with the
  // copy-to-clipboard text.
  const getIPValue = () => {
    const hop = data.row?.original as TracerouteHop | undefined;
    if (cellId === 'ip_address' && hop) {
      return formatHopIP(hop);
    }
    return data.value;
  };

  // A plain value, with the traceroute blank in place of a missing one.
  const mono = (v: React.ReactNode): JSX.Element => (
    <MonoField v={v} blank={web.text.tracerouteNoValue} />
  );

  const component = {
    hop_number: mono(data.value),
    ip_address: mono(getIPValue()),
    display_ip: mono(data.value), // For truncated IPv6 display
    hostname: <HostnameField hostname={data.value} />,
    loss_pct: <LossField loss={data.value} />,
    sent_count: mono(data.value),
    last_rtt: <LatencyField rtt={data.value} />,
    avg_rtt: <LatencyField rtt={data.value} />,
    best_rtt: <LatencyField rtt={data.value} />,
    worst_rtt: <LatencyField rtt={data.value} />,
    asn: <ASNField asn={data.value} org={data.row?.original?.org || data.row?.values?.org} />,
    org: null, // Hidden, displayed as part of ASN
    prefix: mono(data.value),
    country: mono(data.value),
    rir: mono(data.value),
    allocated: mono(data.value),
    rtt1: null, // Not displayed directly in table
    rtt2: null, // Not displayed directly in table
    rtt3: null, // Not displayed directly in table
  };

  return component[cellId] ?? mono(data.value);
};
