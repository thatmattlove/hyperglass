import { Button } from '@chakra-ui/react';
import { useConfig } from '~/context';
import { DynamicIcon, Tooltip } from '~/elements';

interface PathButtonProps {
  onOpen(): void;
}

export const PathButton = (props: PathButtonProps): JSX.Element => {
  const { onOpen } = props;
  const { web } = useConfig();
  const label = web.text.viewAsPath;
  return (
    <Tooltip showArrow content={label} positioning={{ placement: 'top' }}>
      <Button
        mx={{ base: 0, sm: 1 }}
        size="sm"
        variant="ghost"
        onClick={onOpen}
        aria-label={label}
        colorPalette="secondary"
      >
        <DynamicIcon icon={{ bi: 'BiNetworkChart' }} boxSize="16px" />
      </Button>
    </Tooltip>
  );
};
