import { Button, Stack, Text, VStack, useDisclosure } from '@chakra-ui/react';
import { useMemo, useState } from 'react';
import { Prompt } from '~/components';
import { useConfig } from '~/context';
import { DynamicIcon } from '~/elements';
import { useColorValue, useStrf, useWtf } from '~/hooks';

interface UserIPProps {
  setTarget(target: string): void;
}

export const UserIP = (props: UserIPProps): JSX.Element => {
  const { setTarget } = props;
  const { onOpen, ...disclosure } = useDisclosure();
  const strF = useStrf();
  const { web } = useConfig();

  const errorColor = useColorValue('red.500', 'red.300');

  const noIPv4 = strF(web.text.noIp, { protocol: 'IPv4' });
  const noIPv6 = strF(web.text.noIp, { protocol: 'IPv6' });

  const [ipv4, ipv6, query] = useWtf();

  const hasResult = useMemo(
    () => (!ipv4.isError || !ipv6.isError) && (ipv4.data?.ip !== null || ipv6.data?.ip !== null),
    [ipv4, ipv6],
  );

  const show4 = useMemo(() => !ipv4.isError && ipv4.data?.ip !== null, [ipv4]);
  const show6 = useMemo(() => !ipv6.isError && ipv6.data?.ip !== null, [ipv6]);

  // The external lookup sends the visitor's address to a third party, so ask first.
  const [confirmed, setConfirmed] = useState(web.myIp !== 'external');

  function handleOpen(): void {
    onOpen();
    if (confirmed) {
      query();
    }
  }

  function handleConfirm(): void {
    setConfirmed(true);
    query();
  }

  if (web.myIp === 'off') {
    return <></>;
  }

  return (
    <Prompt
      trigger={
        <Button size="sm" onClick={handleOpen}>
          {web.text.ipButton}
        </Button>
      }
      onOpen={handleOpen}
      {...disclosure}
    >
      {!confirmed ? (
        <VStack w="100%" gap={4} justify="center">
          <Text fontSize="sm" textAlign="center">
            {web.text.ipLookupNotice}
          </Text>
          <Button size="sm" colorPalette="primary" onClick={handleConfirm}>
            {web.text.ipLookupConfirm}
          </Button>
        </VStack>
      ) : (
        <VStack w="100%" gap={4} justify="center">
          {hasResult && (
            <Text fontSize="sm" textAlign="center">
              {web.text.ipSelect}
            </Text>
          )}
          <Stack gap={2}>
            {show4 && (
              <Button
                size="sm"
                fontSize="xs"
                fontFamily="mono"
                colorPalette="primary"
                disabled={ipv4.isError}
                loading={ipv4.isLoading}
                justifyContent="space-between"
                onClick={() => {
                  ipv4?.data?.ip && setTarget(ipv4.data.ip);
                  disclosure.onClose();
                }}
              >
                {ipv4?.data?.ip ?? noIPv4}
                <DynamicIcon icon={{ fa: 'FaArrowCircleRight' }} boxSize="18px" />
              </Button>
            )}
            {show6 && (
              <Button
                size="sm"
                fontSize="xs"
                fontFamily="mono"
                colorPalette="secondary"
                disabled={ipv6.isError}
                loading={ipv6.isLoading}
                justifyContent="space-between"
                onClick={() => {
                  ipv6?.data?.ip && setTarget(ipv6.data.ip);
                  disclosure.onClose();
                }}
              >
                {ipv6?.data?.ip ?? noIPv6}
                <DynamicIcon icon={{ fa: 'FaArrowCircleRight' }} boxSize="18px" />
              </Button>
            )}
            {!hasResult && (
              <Text fontSize="sm" textAlign="center" color={errorColor}>
                {web.text.ipError}
              </Text>
            )}
          </Stack>
        </VStack>
      )}
    </Prompt>
  );
};
