import {
  Box,
  Checkbox as ChakraCheckbox,
  Code as ChakraCode,
  Heading as ChakraHeading,
  Link as ChakraLink,
  Table as ChakraTable,
  Text as ChakraText,
  List,
  Separator,
} from '@chakra-ui/react';
import { CodeBlock as CustomCodeBlock } from '~/elements';
import { useColorValue, useToken } from '~/hooks';

import type { HeadingProps as ChakraHeadingProps } from '@chakra-ui/react';
import type { ExtraProps } from 'react-markdown';

type Props<T extends keyof JSX.IntrinsicElements> = JSX.IntrinsicElements[T] & ExtraProps;

type HastElement = NonNullable<ExtraProps['node']>;
type HastContent = HastElement['children'][number];

type Level = 1 | 2 | 3 | 4 | 5 | 6;

const levelMap: Record<Level, ChakraHeadingProps> = {
  1: { as: 'h1', size: 'lg', fontWeight: 'bold' },
  2: { as: 'h2', size: 'lg', fontWeight: 'normal' },
  3: { as: 'h3', size: 'lg', fontWeight: 'bold' },
  4: { as: 'h4', size: 'md', fontWeight: 'normal' },
  5: { as: 'h5', size: 'md', fontWeight: 'bold' },
  6: { as: 'h6', size: 'sm', fontWeight: 'bold' },
};

/** Collect the text of a hast node, so a fenced code block renders as plain text. */
function textOf(node: HastElement | HastContent | undefined): string {
  if (node === undefined) {
    return '';
  }
  if (node.type === 'text') {
    return node.value;
  }
  if (node.type === 'element') {
    return node.children.map(textOf).join('');
  }
  return '';
}

export const Checkbox = (props: Props<'input'>): JSX.Element => (
  <ChakraCheckbox.Root checked={props.checked ?? false} readOnly mr={2} verticalAlign="middle">
    <ChakraCheckbox.HiddenInput />
    <ChakraCheckbox.Control />
  </ChakraCheckbox.Root>
);

export const Input = (props: Props<'input'>): JSX.Element | null =>
  props.type === 'checkbox' ? <Checkbox {...props} /> : null;

export const OrderedListElement = (props: Props<'ol'>): JSX.Element => (
  <List.Root as="ol" ms="1em">
    {props.children}
  </List.Root>
);

export const UnorderedListElement = (props: Props<'ul'>): JSX.Element => (
  <List.Root as="ul" ms="1em">
    {props.children}
  </List.Root>
);

export const ListItem = (props: Props<'li'>): JSX.Element => (
  <List.Item _marker={{ color: 'inherit' }}>{props.children}</List.Item>
);

export const heading =
  (level: Level) =>
  (props: Props<'h1'>): JSX.Element => (
    <ChakraHeading {...levelMap[level]}>{props.children}</ChakraHeading>
  );

export const Link = (props: Props<'a'>): JSX.Element => {
  const color = useColorValue('blue.500', 'blue.300');
  return (
    <ChakraLink
      target="_blank"
      rel="noopener noreferrer"
      color={color}
      href={props.href}
      title={props.title}
    >
      {props.children}
    </ChakraLink>
  );
};

export const CodeBlock = (props: Props<'pre'>): JSX.Element => (
  <CustomCodeBlock>{textOf(props.node)}</CustomCodeBlock>
);

export const Paragraph = (props: Props<'p'>): JSX.Element => (
  <ChakraText
    my={4}
    css={{
      '&:first-of-type': { marginTop: useToken('spacing', '2') },
      '&:last-of-type': { marginBottom: 0 },
    }}
  >
    {props.children}
  </ChakraText>
);

export const InlineCode = (props: Props<'code'>): JSX.Element => (
  <ChakraCode borderRadius="md" px={1}>
    {props.children}
  </ChakraCode>
);

export const Divider = (): JSX.Element => <Separator my={2} />;

export const Table = (props: Props<'table'>): JSX.Element => (
  <ChakraTable.Root my={4} variant="line" size="md">
    {props.children}
  </ChakraTable.Root>
);

export const TableRow = (props: Props<'tr'>): JSX.Element => (
  <ChakraTable.Row>{props.children}</ChakraTable.Row>
);

export const TableBody = (props: Props<'tbody'>): JSX.Element => (
  <ChakraTable.Body>{props.children}</ChakraTable.Body>
);

export const TableHead = (props: Props<'thead'>): JSX.Element => (
  <ChakraTable.Header>{props.children}</ChakraTable.Header>
);

export const TableHeaderCell = (props: Props<'th'>): JSX.Element => (
  <ChakraTable.ColumnHeader>{props.children}</ChakraTable.ColumnHeader>
);

export const TableCell = (props: Props<'td'>): JSX.Element => (
  <ChakraTable.Cell>{props.children}</ChakraTable.Cell>
);

export const Br = (): JSX.Element => <Box as="br" m={16} />;
