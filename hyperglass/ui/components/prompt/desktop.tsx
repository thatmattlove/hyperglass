import { CloseButton, Popover, Portal } from '@chakra-ui/react';
import { useRef } from 'react';
import { useColorValue } from '~/hooks';

import type { PromptProps } from './types';

const TABBABLE = [
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  'button:not([disabled])',
  'a[href]',
  'area[href]',
  'iframe',
  'object',
  'embed',
  '[tabindex]',
  '[contenteditable]',
].join(', ');

/** The elements in `container` that Tab reaches, in document order. */
function getAllTabbable(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(TABBABLE)).filter(
    el => el.tabIndex >= 0,
  );
}

/** Whether `element` is shown: neither it nor an ancestor is `display: none` or hidden. */
function isShown(element: HTMLElement): boolean {
  for (let el: HTMLElement | null = element; el !== null; el = el.parentElement) {
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') {
      return false;
    }
  }
  return true;
}

export const DesktopPrompt = (props: PromptProps): JSX.Element => {
  const { trigger, children, open, onOpen, onClose } = props;
  const bg = useColorValue('white', 'gray.900');
  const contentRef = useRef<HTMLDivElement>(null);

  /**
   * Where focus goes once the popover closes: where `handleKeyDown` moved it, outside the
   * popover, or else the trigger.
   */
  function finalFocus(): HTMLElement | null {
    const active = document.activeElement;
    if (
      active instanceof HTMLElement &&
      active !== document.body &&
      !contentRef.current?.contains(active)
    ) {
      return active;
    }
    return null;
  }

  /**
   * The popover is rendered at the end of the page (see below), so the browser's own
   * order would take Tab from its last element to the end of the page, and Shift+Tab
   * from its first to what comes before it there. Keep the order it would have next to
   * its trigger: Tab from the last element goes to the element after the trigger, and
   * Shift+Tab from the first (or from the popover itself) to the trigger, closing the
   * popover. Focus moves before it closes, so Popover doesn't return it to the trigger.
   */
  function handleKeyDown(event: React.KeyboardEvent<HTMLElement>): void {
    if (event.key !== 'Tab') {
      return;
    }
    const content = event.currentTarget;
    const triggerElement = document.querySelector<HTMLElement>(`[aria-controls="${content.id}"]`);
    if (triggerElement === null) {
      return;
    }
    const inside = getAllTabbable(content).filter(isShown);
    const active = document.activeElement;
    if (event.shiftKey) {
      if (active === content || active === inside[0]) {
        event.preventDefault();
        triggerElement.focus();
        onClose();
      }
      return;
    }
    if (active !== inside[inside.length - 1]) {
      return;
    }
    const page = getAllTabbable(document.body).filter(el => !content.contains(el) && isShown(el));
    const index = page.indexOf(triggerElement);
    const next = index === -1 ? undefined : page[index + 1];
    if (next !== undefined) {
      event.preventDefault();
      next.focus();
      onClose();
    }
  }

  return (
    <Popover.Root
      closeOnInteractOutside={false}
      open={open}
      onOpenChange={e => (e.open ? onOpen?.() : onClose())}
      finalFocusEl={finalFocus}
      // `handleKeyDown` keeps the Tab order and closes the popover: Chakra UI's own Tab
      // handling for a popover in a portal would move focus first.
      portalled={false}
    >
      <Popover.Trigger asChild>{trigger}</Popover.Trigger>
      {/* Render the popover in the page's body. The trigger sits in the target field's
          input group, which is a stacking context (`isolation: isolate`): a popover
          inside it is painted under the submit button that follows it in the form. */}
      <Portal>
        <Popover.Positioner>
          <Popover.Content
            ref={contentRef}
            css={{ '--popover-bg': `colors.${bg}` }}
            onKeyDown={handleKeyDown}
          >
            <Popover.Arrow>
              <Popover.ArrowTip />
            </Popover.Arrow>
            <Popover.CloseTrigger asChild>
              <CloseButton size="sm" aria-label="Close" />
            </Popover.CloseTrigger>
            <Popover.Body p={6}>{children}</Popover.Body>
          </Popover.Content>
        </Popover.Positioner>
      </Portal>
    </Popover.Root>
  );
};
