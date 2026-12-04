import { Button, CloseButton, Dialog, Portal } from '@chakra-ui/react';
import { useEffect } from 'react';
import { If, Then } from 'react-if';
import { useConfig } from '~/context';
import { Markdown } from '~/elements';
import { useColorValue, useGreeting, useOpposingColor } from '~/hooks';

import type { DialogContentProps } from '@chakra-ui/react';

export const Greeting = (props: DialogContentProps): JSX.Element => {
  const { web, content } = useConfig();
  const { isAck, isOpen, open, ack } = useGreeting();

  const bg = useColorValue('white', 'gray.800');
  const color = useOpposingColor(bg);

  useEffect(() => {
    if (!web.greeting.enable && !web.greeting.required) {
      ack(true, false);
    }
    // Read the acknowledgement from the store, not from the render. While React hydrates
    // the prerendered page, zustand renders the store's initial state, so `isAck` is
    // `false` here even for a visitor whose acknowledgement is stored. `isAck` stays a
    // dependency so the effect runs again when it changes.
    if (!useGreeting.getState().isAck && web.greeting.enable) {
      open();
    }
  }, [isAck, open, web.greeting.enable, web.greeting.required, ack]);
  return (
    <Dialog.Root
      size="lg"
      placement="center"
      onOpenChange={e => !e.open && ack(false, web.greeting.required)}
      open={isOpen}
      motionPreset="slide-in-bottom"
      closeOnEscape={web.greeting.required}
      closeOnInteractOutside={web.greeting.required}
    >
      <Portal>
        <Dialog.Backdrop />
        <Dialog.Positioner>
          <Dialog.Content
            py={4}
            bg={bg}
            color={color}
            borderRadius="md"
            maxW={{ base: '95%', md: '75%' }}
            {...props}
          >
            <Dialog.Header>
              <Dialog.Title>{web.greeting.title}</Dialog.Title>
            </Dialog.Header>
            <If condition={!web.greeting.required}>
              <Then>
                <Dialog.CloseTrigger asChild>
                  <CloseButton size="sm" aria-label="Close" />
                </Dialog.CloseTrigger>
              </Then>
            </If>
            <Dialog.Body>
              <Markdown content={content.greeting} />
            </Dialog.Body>
            <Dialog.Footer>
              <Button colorPalette="primary" onClick={() => ack(true, web.greeting.required)}>
                {web.greeting.button}
              </Button>
            </Dialog.Footer>
          </Dialog.Content>
        </Dialog.Positioner>
      </Portal>
    </Dialog.Root>
  );
};
