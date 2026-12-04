import { CloseButton, Dialog, Portal } from '@chakra-ui/react';
import { useColorValue } from '~/hooks';

import type { PromptProps } from './types';

export const MobilePrompt = (props: PromptProps): JSX.Element => {
  const { children, trigger, open, onClose } = props;
  const bg = useColorValue('white', 'gray.900');
  return (
    <>
      {trigger}
      <Dialog.Root
        size="xs"
        placement="center"
        closeOnEscape={false}
        closeOnInteractOutside={false}
        motionPreset="slide-in-bottom"
        open={open}
        onOpenChange={e => !e.open && onClose()}
      >
        <Portal>
          <Dialog.Backdrop />
          <Dialog.Positioner>
            <Dialog.Content bg={bg}>
              <Dialog.CloseTrigger asChild>
                <CloseButton size="sm" aria-label="Close" />
              </Dialog.CloseTrigger>
              <Dialog.Body px={4} py={10}>
                {children}
              </Dialog.Body>
            </Dialog.Content>
          </Dialog.Positioner>
        </Portal>
      </Dialog.Root>
    </>
  );
};
