import {
  ASPath,
  Active,
  Age,
  Communities,
  HideableField,
  MonoField,
  NextHop,
  OriginAS,
  RPKIState,
  Weight,
} from './fields';

import type { CellRenderProps } from '~/types';

interface CellProps {
  data: CellRenderProps;
  rawData: StructuredResponse;
}

export const Cell = (props: CellProps): JSX.Element | null => {
  const { data, rawData } = props;
  const cellId = data.column.id as keyof Route;
  const component: Partial<Record<keyof Route, JSX.Element>> = {
    med: <MonoField v={data.value} />,
    age: <Age inSeconds={data.value} />,
    prefix: <MonoField v={data.value} />,
    next_hop: (
      <NextHop
        ip={data.value}
        asn={data.row.original.next_hop_asn}
        org={data.row.original.next_hop_org}
        country={data.row.original.next_hop_country}
      />
    ),
    peer_rid: <MonoField v={data.value} />,
    source_as: <OriginAS asn={data.value} asSetOrigin={data.row.original.as_set_origin} />,
    active: <Active isActive={data.value} />,
    source_rid: <HideableField v={data.value} />,
    local_preference: <MonoField v={data.value} />,
    communities: <Communities communities={data.value} />,
    // Absent from routes shared before the field existed.
    ext_communities: <Communities communities={data.value ?? []} extended />,
    as_path: (
      <ASPath
        path={data.value}
        active={data.row.values.active}
        asnOrgs={rawData.asn_organizations}
      />
    ),
    rpki_state: <RPKIState state={data.value} active={data.row.values.active} />,
    weight: <Weight weight={data.value} winningWeight={rawData.winning_weight} />,
  };
  return component[cellId] ?? null;
};
