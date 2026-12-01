import { Text, Tooltip, Badge, Link } from '@chakra-ui/react';
import { useConfig } from '~/context';
import { formatAsnOrg, formatHopASN, formatHopHostname, formatHopLoss, formatHopRTT } from '~/util';

import type { TextProps } from '@chakra-ui/react';

interface ASNFieldProps extends TextProps {
  asn: string | null;
  org: string | null;
}

interface HostnameFieldProps extends TextProps {
  hostname: string | null;
}

interface LatencyFieldProps extends TextProps {
  rtt: number | null;
}

interface LossFieldProps extends TextProps {
  loss: number | null;
}

export const ASNField = (props: ASNFieldProps): JSX.Element => {
  const { asn, org, ...rest } = props;
  const { web } = useConfig();

  // Shared with the copy-to-clipboard text: "12345" or "IXP", or null when missing.
  const asnDisplay = formatHopASN(asn);

  if (asnDisplay === null) {
    return (
      <Text as="span" fontSize="sm" color="gray.500" {...rest}>
        {web.text.tracerouteNoValue}
      </Text>
    );
  }

  // "ASN - ORG" ("IXP - <name>" for exchange-point hops), as the BGP tooltips show it.
  const tooltipLabel = formatAsnOrg(asnDisplay, org);

  const isNumericAsn = /^\d+$/.test(asnDisplay);
  const content = isNumericAsn ? (
    <Link
      href={`https://bgp.tools/as/${asnDisplay}`}
      isExternal
      fontSize="sm"
      fontFamily="mono"
      cursor="pointer"
    >
      {asnDisplay}
    </Link>
  ) : (
    <Text as="span" fontSize="sm" fontFamily="mono" cursor="help" {...rest}>
      {asnDisplay}
    </Text>
  );

  return (
    <Tooltip hasArrow label={tooltipLabel} placement="top">
      {content}
    </Tooltip>
  );
};

export const HostnameField = (props: HostnameFieldProps): JSX.Element => {
  const { hostname: rawHostname, ...rest } = props;
  const { web } = useConfig();
  const hostname = formatHopHostname(rawHostname);

  if (hostname === null) {
    return (
      <Text as="span" fontSize="sm" color="gray.500" {...rest}>
        {web.text.tracerouteNoValue}
      </Text>
    );
  }

  return (
    <Tooltip hasArrow label={hostname} placement="top">
      <Text as="span" fontSize="sm" fontFamily="mono" noOfLines={1} maxW="350px" {...rest}>
        {hostname}
      </Text>
    </Tooltip>
  );
};

export const LatencyField = (props: LatencyFieldProps): JSX.Element => {
  const { rtt, ...rest } = props;
  const { web } = useConfig();
  const rttDisplay = formatHopRTT(rtt);

  if (rtt === null || rtt === undefined || rttDisplay === null) {
    return (
      <Text as="span" fontSize="sm" color="gray.500" {...rest}>
        {web.text.tracerouteNoRtt}
      </Text>
    );
  }

  // Color-code latency: green < 50ms, yellow < 200ms, red >= 200ms
  const getLatencyColor = (latency: number) => {
    if (latency < 50) return 'green.500';
    if (latency < 200) return 'yellow.500';
    return 'red.500';
  };

  return (
    <Text as="span" fontSize="sm" fontFamily="mono" color={getLatencyColor(rtt)} {...rest}>
      {rttDisplay}
    </Text>
  );
};

export const LossField = (props: LossFieldProps): JSX.Element => {
  const { loss, ...rest } = props;
  const { web } = useConfig();
  // Shared with the copy-to-clipboard text.
  const lossDisplay = formatHopLoss(loss);

  if (loss === null || loss === undefined || lossDisplay === null) {
    return (
      <Text as="span" fontSize="sm" color="gray.500" {...rest}>
        {web.text.tracerouteNoValue}
      </Text>
    );
  }

  // Color-code loss: green = 0%, yellow < 50%, red >= 50%
  const getLossColor = (lossPercent: number) => {
    if (lossPercent === 0) return 'green.500';
    if (lossPercent < 50) return 'yellow.500';
    return 'red.500';
  };

  return (
    <Badge
      fontSize="sm"
      fontFamily="mono"
      variant="solid"
      colorScheme={loss === 0 ? 'green' : loss < 50 ? 'yellow' : 'red'}
      {...rest}
    >
      {lossDisplay}
    </Badge>
  );
};
