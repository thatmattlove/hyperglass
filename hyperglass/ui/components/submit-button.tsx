import { CloseButton, Dialog, IconButton, Popover, Portal } from '@chakra-ui/react';
import { forwardRef } from 'react';
import { useFormContext } from 'react-hook-form';
import { Else, If, Then } from 'react-if';
import { useShallow } from 'zustand/react/shallow';
import { ResolvedTarget } from '~/components';
import { useConfig } from '~/context';
import { DynamicIcon } from '~/elements';
import { useColorValue, useFormState, useMobile } from '~/hooks';

import type { IconButtonProps } from '@chakra-ui/react';

type SubmitButtonProps = Omit<IconButtonProps, 'aria-label'>;

interface ResponsiveSubmitButtonProps {
  isOpen: boolean;
  onClose(): void;
  children: React.ReactNode;
}

const _SubmitIcon: React.ForwardRefRenderFunction<
  HTMLButtonElement,
  Omit<IconButtonProps, 'aria-label'>
> = (props: Omit<IconButtonProps, 'aria-label'>, ref) => {
  const { loading, ...rest } = props;
  const { web } = useConfig();
  return (
    <IconButton
      ref={ref}
      size="lg"
      width={16}
      type="submit"
      title={web.text.submitQuery}
      colorPalette="primary"
      loading={loading}
      aria-label={web.text.submitQuery}
      {...rest}
    >
      <DynamicIcon icon={{ fi: 'FiSearch' }} />
    </IconButton>
  );
};
const SubmitIcon = forwardRef<HTMLButtonElement, Omit<IconButtonProps, 'aria-label'>>(_SubmitIcon);

/**
 * Mobile Submit Button
 */
const MSubmitButton = (props: ResponsiveSubmitButtonProps): JSX.Element => {
  const { children, isOpen, onClose } = props;
  const bg = useColorValue('white', 'gray.900');
  return (
    <>
      {children}
      <Dialog.Root
        size="xs"
        placement="center"
        open={isOpen}
        onOpenChange={e => !e.open && onClose()}
        closeOnEscape={false}
        closeOnInteractOutside={false}
        motionPreset="slide-in-bottom"
      >
        <Portal>
          <Dialog.Backdrop />
          <Dialog.Positioner>
            <Dialog.Content bg={bg}>
              <Dialog.CloseTrigger asChild>
                <CloseButton size="sm" aria-label="Close" />
              </Dialog.CloseTrigger>
              <Dialog.Body px={4} py={10}>
                {isOpen && <ResolvedTarget errorClose={onClose} />}
              </Dialog.Body>
            </Dialog.Content>
          </Dialog.Positioner>
        </Portal>
      </Dialog.Root>
    </>
  );
};

/**
 * Desktop Submit Button
 */
const DSubmitButton = (props: ResponsiveSubmitButtonProps): JSX.Element => {
  const { children, isOpen, onClose } = props;
  const bg = useColorValue('white', 'gray.900');
  return (
    <Popover.Root
      open={isOpen}
      onOpenChange={e => !e.open && onClose()}
      closeOnInteractOutside={false}
    >
      {/* An anchor, not a trigger: a trigger would make the submit button a plain button. */}
      <Popover.Anchor asChild>{children}</Popover.Anchor>
      <Popover.Positioner>
        <Popover.Content css={{ '--popover-bg': `colors.${bg}` }}>
          <Popover.Arrow>
            <Popover.ArrowTip />
          </Popover.Arrow>
          <Popover.CloseTrigger asChild>
            <CloseButton size="sm" aria-label="Close" />
          </Popover.CloseTrigger>
          <Popover.Body p={6}>{isOpen && <ResolvedTarget errorClose={onClose} />}</Popover.Body>
        </Popover.Content>
      </Popover.Positioner>
    </Popover.Root>
  );
};

export const SubmitButton = (props: SubmitButtonProps): JSX.Element => {
  const isMobile = useMobile();
  const loading = useFormState(s => s.loading);
  const {
    resolvedIsOpen,
    resolvedClose,
    reset: resetForm,
  } = useFormState(
    useShallow(({ resolvedIsOpen, resolvedClose, reset }) => ({
      resolvedIsOpen,
      resolvedClose,
      reset,
    })),
  );

  const { reset } = useFormContext();

  async function handleClose() {
    reset();
    resetForm();
    resolvedClose();
  }

  return (
    <If condition={isMobile}>
      <Then>
        <MSubmitButton isOpen={resolvedIsOpen} onClose={handleClose}>
          <SubmitIcon loading={loading} {...props} />
        </MSubmitButton>
      </Then>
      <Else>
        <DSubmitButton isOpen={resolvedIsOpen} onClose={handleClose}>
          <SubmitIcon loading={loading} {...props} />
        </DSubmitButton>
      </Else>
    </If>
  );
};
