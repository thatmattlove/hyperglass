import { Alert, Box, Button, VStack } from '@chakra-ui/react';
import { NoConfig } from '~/elements';

import type { CenterProps } from '@chakra-ui/react';
import type { ConfigLoadError } from '~/util';

interface LoadErrorProps extends CenterProps {
  /**
   * Error thrown by `getHyperglassConfig` when any errors occur.
   */
  error: ConfigLoadError;

  /**
   * Callback to retry the config fetch.
   */
  retry: () => void;

  /**
   * If `true`, the UI is currently retrying the config fetch.
   */
  inProgress: boolean;
}

/**
 * Error component to be displayed when the hyperglass UI is unable to communicate with the
 * hyperglass API to retrieve its configuration.
 */
export const LoadError = (props: LoadErrorProps): JSX.Element => {
  const { error, retry, inProgress, ...rest } = props;

  return (
    <NoConfig {...rest}>
      <Alert.Root
        role="alert"
        status="error"
        height="200px"
        variant="subtle"
        borderRadius="lg"
        textAlign="center"
        alignItems="center"
        flexDirection="column"
        justifyContent="center"
        maxW={{ base: '95%', md: '80%', lg: '60%', xl: '40%' }}
      >
        <Box pos="absolute" right={0} top={0} m={4}>
          <Button
            size="sm"
            variant="outline"
            colorPalette="red"
            loading={inProgress}
            onClick={() => retry()}
          >
            Retry
          </Button>
        </Box>
        <Alert.Indicator boxSize={8} mr={0} />
        <VStack gap={2}>
          <Alert.Title mt={4} mb={1} fontSize="xl">
            Error Loading Configuration
          </Alert.Title>
          <Alert.Description>
            <span>{error.baseMessage}</span>
            <Box as="span" fontWeight="bold">
              {` ${error.url}`}
            </Box>
          </Alert.Description>
          {typeof error.detail !== 'undefined' && (
            <Alert.Description fontWeight="light">{error.detail}</Alert.Description>
          )}
        </VStack>
      </Alert.Root>
    </NoConfig>
  );
};
