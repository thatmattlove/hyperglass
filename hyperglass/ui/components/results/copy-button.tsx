import { Button, useClipboard } from '@chakra-ui/react';
import { useConfig } from '~/context';
import { DynamicIcon, Tooltip } from '~/elements';

import type { ButtonProps } from '@chakra-ui/react';

interface CopyButtonProps extends ButtonProps {
  copyValue: string;
}

export const CopyButton = (props: CopyButtonProps): JSX.Element => {
  const { copyValue, ...rest } = props;
  // Shows the check mark for 1.5 seconds, as Chakra UI v2's `useClipboard` did.
  const { copy, copied } = useClipboard({ value: copyValue, timeout: 1500 });
  const { web } = useConfig();
  const label = web.text.copyOutput;
  return (
    <Tooltip showArrow content={label} positioning={{ placement: 'top' }}>
      <Button
        mx={{ base: 0, sm: 1 }}
        size="sm"
        variant="ghost"
        onClick={copy}
        aria-label={label}
        colorPalette="secondary"
        {...rest}
      >
        <DynamicIcon icon={{ fi: copied ? 'FiCheck' : 'FiCopy' }} boxSize="16px" />
      </Button>
    </Tooltip>
  );
};
