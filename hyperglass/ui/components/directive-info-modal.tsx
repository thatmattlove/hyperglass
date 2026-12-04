import { CloseButton, Dialog, IconButton, Portal, useDisclosure } from '@chakra-ui/react';
import { DynamicIcon, Markdown, ScaleFade } from '~/elements';
import { useColorValue } from '~/hooks';

import type { DialogContentProps } from '@chakra-ui/react';

interface DirectiveInfoModalProps extends Omit<DialogContentProps, 'title'> {
  title: string | null;
  item: string | null;
  name: string;
  visible: boolean;
}

export const DirectiveInfoModal = (props: DirectiveInfoModalProps): JSX.Element => {
  const { visible, item, name, title, ...rest } = props;
  const { open, onOpen, onClose } = useDisclosure();
  const bg = useColorValue('whiteSolid.50', 'blackSolid.700');
  const color = useColorValue('black', 'white');
  if (item === null) {
    return <></>;
  }
  return (
    <>
      <ScaleFade in={visible} unmountOnExit>
        <IconButton
          mb={1}
          ml={1}
          h="auto"
          minH={3}
          minW={3}
          size="md"
          variant="plain"
          onClick={onOpen}
          colorPalette="blue"
          aria-label={`${title} Details`}
        >
          <DynamicIcon icon={{ fa: 'InfoCircle' }} />
        </IconButton>
      </ScaleFade>
      <Dialog.Root
        open={open}
        onOpenChange={e => !e.open && onClose()}
        size="xl"
        motionPreset="scale"
      >
        <Portal>
          <Dialog.Backdrop />
          <Dialog.Positioner>
            <Dialog.Content bg={bg} color={color} py={4} borderRadius="md" {...rest}>
              <Dialog.Header>
                <Dialog.Title>{title}</Dialog.Title>
              </Dialog.Header>
              <Dialog.CloseTrigger asChild>
                <CloseButton size="sm" aria-label="Close" />
              </Dialog.CloseTrigger>
              <Dialog.Body>
                <Markdown content={item} />
              </Dialog.Body>
            </Dialog.Content>
          </Dialog.Positioner>
        </Portal>
      </Dialog.Root>
    </>
  );
};
