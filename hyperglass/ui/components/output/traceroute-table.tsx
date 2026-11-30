import { createContext, useContext, useMemo } from 'react';
import { Flex } from '@chakra-ui/react';
import { Table } from '~/components';
import { useConfig } from '~/context';
import { tracerouteColumns } from '~/util';
import { TracerouteCell } from './traceroute-cell';

import type { FlexProps } from '@chakra-ui/react';
import type { TracerouteCellRenderProps } from '~/types';

type TracerouteTableProps = Swap<FlexProps, 'children', TracerouteResult>;

// A stable cell component, so async enrichment updates cells in place instead of
// remounting them. See BGPTable (#86).
const TracerouteTableData = createContext<TracerouteResult | null>(null);

const TracerouteTableCell = (props: TracerouteCellRenderProps): JSX.Element | null => {
  const data = useContext(TracerouteTableData);
  return data === null ? null : <TracerouteCell data={props} rawData={data} />;
};

export const TracerouteTable = (props: TracerouteTableProps): JSX.Element => {
  const { children: data, ...rest } = props;
  const { web } = useConfig();
  const columns = useMemo(() => tracerouteColumns(web.text), [web.text]);

  return (
    <Flex my={8} justify="center" maxW="100%" w="100%" {...rest}>
      <TracerouteTableData.Provider value={data}>
        <Table<TracerouteHop>
          columns={columns}
          bordersHorizontal
          data={data.hops}
          Cell={TracerouteTableCell}
        />
      </TracerouteTableData.Provider>
    </Flex>
  );
};
