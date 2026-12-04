import { ButtonGroup, IconButton } from '@chakra-ui/react';
import { useReactFlow } from 'reactflow';
import { useConfig } from '~/context';
import { DynamicIcon } from '~/elements';

export const Controls = (): JSX.Element => {
  const { fitView, zoomIn, zoomOut } = useReactFlow();
  const { web } = useConfig();
  return (
    <ButtonGroup
      m={4}
      size="sm"
      right={0}
      zIndex={4}
      bottom={0}
      attached
      pos="absolute"
      variant="solid"
      colorPalette="secondary"
    >
      <IconButton onClick={() => zoomIn()} aria-label={web.text.zoomIn}>
        <DynamicIcon icon={{ fi: 'FiPlus' }} />
      </IconButton>
      <IconButton onClick={() => zoomOut()} aria-label={web.text.zoomOut}>
        <DynamicIcon icon={{ fi: 'FiMinus' }} />
      </IconButton>
      <IconButton onClick={() => fitView()} aria-label={web.text.fitNodes}>
        <DynamicIcon icon={{ fi: 'FiSquare' }} />
      </IconButton>
    </ButtonGroup>
  );
};
