import { Center, ChakraProvider, Flex } from '@chakra-ui/react';
import { ThemeProvider } from 'next-themes';
import { noConfigSystem } from '~/util';

import type { CenterProps } from '@chakra-ui/react';

export const NoConfig = (props: CenterProps): JSX.Element => {
  return (
    <ChakraProvider value={noConfigSystem}>
      <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
        <Flex flexDirection="column" minHeight="100vh" w="100%">
          <Center flex="1 1 auto" {...props} />
        </Flex>
      </ThemeProvider>
    </ChakraProvider>
  );
};
