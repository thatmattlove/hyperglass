import { Flex, Text } from '@chakra-ui/react';
import { Else, If, Then } from 'react-if';
import { usePagination, useSortBy, useTable } from 'react-table';
import { useConfig } from '~/context';
import { CardBody, CardFooter, CardHeader, DynamicIcon } from '~/elements';
import { useMobile, useStrf } from '~/hooks';
import { TableBody } from './body';
import { TableIconButton } from './button';
import { TableCell } from './cell';
import { TableHead } from './head';
import { PageSelect } from './page-select';
import { TableRow } from './row';
import { TableMain } from './table';

import type { PluginHook, TableOptions } from 'react-table';
import type { CellRenderProps, TableColumn, Theme } from '~/types';

interface TableProps<T extends object = Route> {
  data: T[];
  striped?: boolean;
  columns: TableColumn<T>[];
  heading?: React.ReactNode;
  bordersVertical?: boolean;
  bordersHorizontal?: boolean;
  Cell?: React.FC<CellRenderProps<T>>;
  rowHighlightProp?: keyof T;
  rowHighlightBg?: Theme.ColorNames;
}

export const Table = <T extends object = Route>(props: TableProps<T>): JSX.Element => {
  const {
    data,
    columns,
    heading,
    Cell,
    rowHighlightBg,
    striped = false,
    rowHighlightProp,
    bordersVertical = false,
    bordersHorizontal = false,
  } = props;

  const isMobile = useMobile();
  const { web } = useConfig();
  const strF = useStrf();

  const defaultColumn = {
    minWidth: 100,
    width: 150,
    maxWidth: 300,
  };

  const hiddenColumns = [] as string[];

  for (const col of columns) {
    if (col.hidden) {
      hiddenColumns.push(String(col.accessor));
    }
  }

  const options = {
    columns,
    defaultColumn,
    data,
    initialState: {
      hiddenColumns,
      pageSize: 50, // Default to 50 rows instead of default 10
    },
  } as TableOptions<T>;

  const plugins = [useSortBy, usePagination] as PluginHook<T>[];

  const instance = useTable<T>(options, ...plugins);

  const {
    page,
    gotoPage,
    nextPage,
    pageCount,
    prepareRow,
    canNextPage,
    pageOptions,
    setPageSize,
    headerGroups,
    previousPage,
    getTableProps,
    canPreviousPage,
    state: { pageIndex, pageSize },
  } = instance;

  return (
    <CardBody>
      {heading && <CardHeader>{heading}</CardHeader>}
      {/* No key= on the mapped rows and cells below: react-table supplies each key through
          the spread get*Props() result. */}
      <TableMain {...getTableProps()}>
        <TableHead>
          {headerGroups.map((headerGroup, i) => (
            // biome-ignore lint/correctness/useJsxKeyInIterable: react-table passes key in getHeaderGroupProps()
            <TableRow index={i} {...headerGroup.getHeaderGroupProps()}>
              {headerGroup.headers.map(column => (
                // biome-ignore lint/correctness/useJsxKeyInIterable: react-table passes key in getHeaderProps()
                <TableCell
                  as="th"
                  align={column.align}
                  {...column.getHeaderProps()}
                  {...column.getSortByToggleProps()}
                >
                  <Text fontSize="sm" fontWeight="bold" display="inline-block">
                    {column.render('Header') as React.ReactNode}
                  </Text>
                  <If condition={column.isSorted}>
                    <Then>
                      <If condition={column.isSortedDesc}>
                        <Then>
                          <DynamicIcon icon={{ fa: 'FaChevronDown' }} boxSize={4} ml={1} />
                        </Then>
                        <Else>
                          <DynamicIcon icon={{ fa: 'FaChevronRight' }} boxSize={4} ml={1} />
                        </Else>
                      </If>
                    </Then>
                    <Else>{''}</Else>
                  </If>
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableHead>
        <TableBody>
          {page.map((row, key) => {
            prepareRow(row);
            const dimText = Boolean((row.original as { filtered?: boolean }).filtered);
            return (
              // biome-ignore lint/correctness/useJsxKeyInIterable: react-table passes key in getRowProps()
              <TableRow
                index={key}
                doStripe={striped}
                highlightBg={rowHighlightBg}
                doHorizontalBorders={bordersHorizontal}
                highlight={rowHighlightProp ? Boolean(row.values[String(rowHighlightProp)]) : false}
                dimText={dimText}
                {...row.getRowProps()}
              >
                {row.cells.map((cell, i) => {
                  const { column, row, value } = cell as unknown as CellRenderProps<T>;
                  return (
                    // biome-ignore lint/correctness/useJsxKeyInIterable: react-table passes key in getCellProps()
                    <TableCell
                      align={cell.column.align}
                      bordersVertical={[bordersVertical, i]}
                      dimText={dimText}
                      {...cell.getCellProps()}
                    >
                      {typeof Cell !== 'undefined' ? (
                        <Cell column={column} row={row} value={value} />
                      ) : (
                        (cell.render('Cell') as React.ReactNode)
                      )}
                    </TableCell>
                  );
                })}
              </TableRow>
            );
          })}
        </TableBody>
      </TableMain>
      <CardFooter>
        <Flex direction="row">
          <TableIconButton
            mr={2}
            onClick={() => gotoPage(0)}
            isDisabled={!canPreviousPage}
            aria-label={web.text.firstPage}
            icon={<DynamicIcon icon={{ fi: 'FiChevronsLeft' }} boxSize={4} />}
          />
          <TableIconButton
            mr={2}
            onClick={() => previousPage()}
            isDisabled={!canPreviousPage}
            aria-label={web.text.previousPage}
            icon={<DynamicIcon icon={{ fa: 'FaChevronLeft' }} boxSize={3} />}
          />
        </Flex>
        <Flex justifyContent="center" alignItems="center">
          <Text fontSize="sm" mr={4} whiteSpace="nowrap">
            {strF(web.text.pageCount, { page: pageIndex + 1, pages: pageOptions.length })}
          </Text>
          {!isMobile && (
            <PageSelect
              value={pageSize}
              onChange={e => {
                setPageSize(Number(e.target.value));
              }}
            />
          )}
        </Flex>
        <Flex direction="row">
          <TableIconButton
            ml={2}
            onClick={nextPage}
            isDisabled={!canNextPage}
            aria-label={web.text.nextPage}
            icon={<DynamicIcon icon={{ fa: 'FaChevronRight' }} boxSize={3} />}
          />
          <TableIconButton
            ml={2}
            isDisabled={!canNextPage}
            aria-label={web.text.lastPage}
            icon={<DynamicIcon icon={{ fi: 'FiChevronsRight' }} boxSize={4} />}
            onClick={() => gotoPage(pageCount ? pageCount - 1 : 1)}
          />
        </Flex>
      </CardFooter>
    </CardBody>
  );
};
