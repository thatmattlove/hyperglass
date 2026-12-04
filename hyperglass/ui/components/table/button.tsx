import { IconButton } from '@chakra-ui/react';

import type { IconButtonProps } from '@chakra-ui/react';

interface TableIconButtonProps extends IconButtonProps {
  icon: React.ReactNode;
}

/** An icon-only table button. Its content is an icon, so callers must name it. */
export const TableIconButton = (props: TableIconButtonProps): JSX.Element => {
  const { icon, ...rest } = props;
  return (
    <IconButton size="sm" borderWidth={1} {...rest}>
      {icon}
    </IconButton>
  );
};
