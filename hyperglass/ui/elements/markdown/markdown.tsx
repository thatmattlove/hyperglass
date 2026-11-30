import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Br,
  CodeBlock,
  Divider,
  heading,
  InlineCode,
  Input,
  Link,
  ListItem,
  OrderedListElement,
  Paragraph,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  UnorderedListElement,
} from './elements';

import type { Components } from 'react-markdown';

interface MarkdownProps {
  content: string;
}

const components: Components = {
  a: Link,
  br: Br,
  code: InlineCode,
  h1: heading(1),
  h2: heading(2),
  h3: heading(3),
  h4: heading(4),
  h5: heading(5),
  h6: heading(6),
  hr: Divider,
  input: Input,
  li: ListItem,
  ol: OrderedListElement,
  p: Paragraph,
  pre: CodeBlock,
  table: Table,
  tbody: TableBody,
  td: TableCell,
  th: TableHeaderCell,
  thead: TableHead,
  tr: TableRow,
  ul: UnorderedListElement,
};

export const Markdown = (props: MarkdownProps): JSX.Element => (
  <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
    {props.content}
  </ReactMarkdown>
);
