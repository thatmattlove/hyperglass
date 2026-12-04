import { Button, CloseButton, Dialog, HStack, Portal, Tag, useDisclosure } from '@chakra-ui/react';
import { useConfig } from '~/context';
import { CodeBlock, DynamicIcon } from '~/elements';
import {
  useBreakpointValue,
  useColorMode,
  useColorValue,
  useTheme,
  // useHyperglassConfig,
} from '~/hooks';

import type { UseDisclosureReturn } from '@chakra-ui/react';

interface TViewer extends Pick<UseDisclosureReturn, 'open' | 'onClose'> {
  title: string;
  children: React.ReactNode;
}

const Viewer = (props: TViewer): JSX.Element => {
  const { title, open, onClose, children } = props;
  const bg = useColorValue('white', 'blackSolid.700');
  const color = useColorValue('black', 'white');
  return (
    <Dialog.Root
      open={open}
      onOpenChange={e => !e.open && onClose()}
      size="full"
      scrollBehavior="inside"
    >
      <Portal>
        <Dialog.Backdrop />
        <Dialog.Positioner>
          <Dialog.Content bg={bg} color={color} py={4} borderRadius="md" maxW="90%" minH="90vh">
            <Dialog.Header>
              <Dialog.Title>{title}</Dialog.Title>
            </Dialog.Header>
            <Dialog.CloseTrigger asChild>
              <CloseButton size="sm" aria-label="Close" />
            </Dialog.CloseTrigger>
            <Dialog.Body>
              <CodeBlock>{children}</CodeBlock>
            </Dialog.Body>
          </Dialog.Content>
        </Dialog.Positioner>
      </Portal>
    </Dialog.Root>
  );
};

export const Debugger = (): JSX.Element => {
  const { open: configOpen, onOpen: onConfigOpen, onClose: configClose } = useDisclosure();
  const { open: themeOpen, onOpen: onThemeOpen, onClose: themeClose } = useDisclosure();
  const { colorMode } = useColorMode();
  const config = useConfig();
  const theme = useTheme();
  const borderColor = useColorValue('gray.100', 'gray.600');
  const mediaSize =
    useBreakpointValue({ base: 'SMALL', md: 'MEDIUM', lg: 'LARGE', xl: 'X-LARGE' }) ?? 'UNKNOWN';
  const tagSize = useBreakpointValue<'sm' | 'lg'>({ base: 'sm', lg: 'lg' }) ?? 'lg';
  const btnSize = useBreakpointValue<'xs' | 'sm'>({ base: 'xs', lg: 'sm' }) ?? 'sm';
  // const { refetch } = useHyperglassConfig();
  return (
    <>
      <HStack
        py={4}
        px={4}
        left={0}
        right={0}
        bottom={0}
        maxW="100%"
        zIndex={1000}
        borderWidth="1px"
        position="relative"
        justifyContent="center"
        borderColor={borderColor}
        gap={{ base: 2, lg: 8 }}
      >
        <Tag.Root size={tagSize} colorPalette="gray">
          <Tag.Label>{colorMode.toUpperCase()}</Tag.Label>
        </Tag.Root>
        <Button size={btnSize} colorPalette="cyan" onClick={onConfigOpen}>
          <DynamicIcon icon={{ bs: 'BsBraces' }} />
          View Config
        </Button>
        <Button size={btnSize} colorPalette="blue" onClick={onThemeOpen}>
          <DynamicIcon icon={{ io: 'IoIosColorPalette' }} />
          View Theme
        </Button>
        {/* <Button
          size={btnSize}
          colorPalette="purple"
          onClick={() => refetch()}
        >
          <DynamicIcon icon={{ hi: 'HiOutlineDownload' }} />
          Reload Config
        </Button> */}
        <Tag.Root size={tagSize} colorPalette="teal">
          <Tag.Label>{mediaSize}</Tag.Label>
        </Tag.Root>
      </HStack>
      <Viewer open={configOpen} onClose={configClose} title="Config">
        {JSON.stringify(config, null, 4)}
      </Viewer>
      <Viewer open={themeOpen} onClose={themeClose} title="Theme">
        {JSON.stringify(theme._config.theme, null, 4)}
      </Viewer>
    </>
  );
};
