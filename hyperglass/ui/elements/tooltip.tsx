import { Tooltip as ChakraTooltip, Portal, useChakraContext } from '@chakra-ui/react';
import { forwardRef } from 'react';

export interface TooltipProps extends ChakraTooltip.RootProps {
  /** The tooltip's text or content. */
  content: React.ReactNode;
  /** Draw an arrow pointing at the trigger. */
  showArrow?: boolean;
  /** Render the trigger alone, with no tooltip. */
  disabled?: boolean;
  /** Background color, a theme color such as `red.500` or a CSS color. */
  bg?: string;
  /** Text color, a theme color such as `white` or a CSS color. */
  color?: string;
  contentProps?: ChakraTooltip.ContentProps;
}

/**
 * Chakra UI's tooltip, composed as its documentation's snippet does. It opens and closes
 * without a delay, as tooltips did in Chakra UI v2.
 */
export const Tooltip = forwardRef<HTMLDivElement, TooltipProps>((props, ref) => {
  const {
    showArrow,
    children,
    disabled,
    content,
    contentProps,
    bg,
    color,
    openDelay = 0,
    closeDelay = 0,
    ...rest
  } = props;
  const system = useChakraContext();

  if (disabled) {
    return <>{children}</>;
  }

  const colors: ChakraTooltip.ContentProps = {};
  if (typeof bg === 'string') {
    colors.css = { '--tooltip-bg': system.token(`colors.${bg}`, bg) };
  }
  if (typeof color === 'string') {
    colors.color = color;
  }

  return (
    <ChakraTooltip.Root openDelay={openDelay} closeDelay={closeDelay} {...rest}>
      <ChakraTooltip.Trigger asChild>{children}</ChakraTooltip.Trigger>
      <Portal>
        <ChakraTooltip.Positioner>
          <ChakraTooltip.Content ref={ref} {...colors} {...contentProps}>
            {showArrow && (
              <ChakraTooltip.Arrow>
                <ChakraTooltip.ArrowTip />
              </ChakraTooltip.Arrow>
            )}
            {content}
          </ChakraTooltip.Content>
        </ChakraTooltip.Positioner>
      </Portal>
    </ChakraTooltip.Root>
  );
});
