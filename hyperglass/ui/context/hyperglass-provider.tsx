import { ChakraProvider } from '@chakra-ui/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from 'next-themes';
import { createContext, useContext, useMemo } from 'react';
import { Toaster } from '~/elements/toaster';
import { makeSystem } from '~/util';

import type { Config } from '~/types';

interface HyperglassProviderProps {
  config: Config;
  children: React.ReactNode;
}

interface ColorModeProviderProps {
  /** The color mode to use until the visitor picks one. `null` follows the system. */
  defaultColorMode: 'light' | 'dark' | null;
  children: React.ReactNode;
}

export const HyperglassContext = createContext<Config>({} as Config);

export const queryClient = new QueryClient();

/**
 * Color mode, through next-themes: it sets the `light` or `dark` class Chakra UI reads on
 * `<html>`, and keeps the visitor's choice under the key Chakra UI v2 used, so a choice
 * made before the upgrade still applies.
 */
export const ColorModeProvider = (props: ColorModeProviderProps): JSX.Element => {
  const { defaultColorMode, children } = props;
  return (
    <ThemeProvider
      attribute="class"
      storageKey="chakra-ui-color-mode"
      defaultTheme={defaultColorMode ?? 'system'}
      enableSystem
      disableTransitionOnChange
    >
      {children}
    </ThemeProvider>
  );
};

export const HyperglassProvider = (props: HyperglassProviderProps): JSX.Element => {
  const { config, children } = props;
  // Empty deps on purpose: the config and theme are fixed at first render.
  const value = useMemo(() => config, []);
  const system = useMemo(() => makeSystem(value.web.theme), []);

  return (
    <HyperglassContext.Provider value={value}>
      <ChakraProvider value={system}>
        <ColorModeProvider defaultColorMode={value.web.theme.defaultColorMode}>
          <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
          <Toaster />
        </ColorModeProvider>
      </ChakraProvider>
    </HyperglassContext.Provider>
  );
};

/**
 * Get the current configuration.
 */
export const useConfig = (): Config => useContext(HyperglassContext);
