import type { UseDisclosureReturn } from '@chakra-ui/react';

type PromptPropsBase = React.PropsWithChildren<
  Omit<Partial<UseDisclosureReturn>, 'open' | 'onClose'> &
    Pick<UseDisclosureReturn, 'open' | 'onClose'>
>;

export interface PromptProps extends PromptPropsBase {
  trigger?: JSX.Element;
}
