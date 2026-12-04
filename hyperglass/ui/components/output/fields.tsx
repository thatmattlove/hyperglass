import { Box, Flex, Link, Menu, Text, VisuallyHidden } from '@chakra-ui/react';
import { forwardRef, useId } from 'react';
import { Else, If, Then } from 'react-if';
import { useConfig } from '~/context';
import { DynamicIcon, Tooltip } from '~/elements';
import { useColorValue, useDayjsLocale, useOpposingColor } from '~/hooks';
import {
  formatAge,
  formatAsnOrg,
  formatCommunity,
  formatRPKIState,
  formatText,
  isBlankValue,
  rpkiStateIndex,
} from '~/util';

import type { TextProps } from '@chakra-ui/react';

interface ActiveProps {
  isActive: boolean;
}

interface MonoFieldProps extends TextProps {
  v: React.ReactNode;
  /** Shown in place of a missing value. Defaults to `web.text.no_value`. */
  blank?: string;
}

interface HideableFieldProps extends TextProps {
  v: React.ReactNode;
}

interface AgeProps extends TextProps {
  inSeconds: number | null;
}

interface OriginASProps extends TextProps {
  asn: number;
  /** The AS path ends in an AS_SET, so the route has no single origin AS. */
  asSetOrigin?: boolean;
}

interface WeightProps extends TextProps {
  weight: number | null;
  winningWeight: 'low' | 'high';
}

interface ASPathProps {
  path: number[];
  active: boolean;
  // Optional ASN -> org map populated when enrichment is enabled
  asnOrgs?: Record<string, { name?: string; country?: string }>;
}

interface NextHopProps extends TextProps {
  ip: string | null;
  asn?: string | null;
  org?: string | null;
  country?: string | null;
}

interface CommunitiesProps {
  communities: string[];
  /** The list holds extended communities, so an empty list shows `web.text.noExtCommunities`. */
  extended?: boolean;
}

interface RPKIStateProps {
  /** 0 invalid, 1 valid, 2 unknown, 3 unverified; any other value is shown as unverified. */
  state: number;
  active: boolean;
}

interface MarkerProps {
  label: string;
  icon: Record<string, string>;
}

interface FocusableTooltipProps extends TextProps {
  label: string;
}

/**
 * Text with a tooltip that keyboard and touch users can open too. The text takes focus,
 * so tabbing to it opens the tooltip, and a tap shows it on touch screens; `closeOnClick`
 * is off so the tap that focuses it doesn't close it again.
 *
 * Screen readers get `label` from a visually hidden description instead of the tooltip,
 * which exists only while it is open: the text names it with `aria-describedby`, and
 * reading the table without moving focus reads it after the text. The tooltip wraps the
 * text and the description because it sets `aria-describedby` on its own trigger, and
 * removes it while closed; focus and pointer events reach it from the text.
 */
const FocusableTooltip = (props: FocusableTooltipProps): JSX.Element => {
  const { label, children, ...rest } = props;
  const descriptionId = useId();
  return (
    <Tooltip showArrow content={label} positioning={{ placement: 'right' }} closeOnClick={false}>
      <Box as="span" display="inline-block">
        <Text
          as="span"
          tabIndex={0}
          display="inline-block"
          borderRadius="sm"
          aria-describedby={descriptionId}
          _focusVisible={{ boxShadow: 'outline', outline: 'none' }}
          {...rest}
        >
          {children}
        </Text>
        <VisuallyHidden id={descriptionId}>{label}</VisuallyHidden>
      </Box>
    </Tooltip>
  );
};

/**
 * An icon that stands for a value, named and explained by `label`. Like
 * `FocusableTooltip`, it takes focus, so keyboard and touch users can open the tooltip.
 */
const Marker = (props: MarkerProps): JSX.Element => {
  const { label, icon } = props;
  return (
    <Tooltip showArrow content={label} positioning={{ placement: 'right' }} closeOnClick={false}>
      <Box
        as="span"
        role="img"
        tabIndex={0}
        display="inline-flex"
        borderRadius="sm"
        aria-label={label}
        _focusVisible={{ boxShadow: 'outline', outline: 'none' }}
      >
        <DynamicIcon icon={icon} aria-hidden />
      </Box>
    </Tooltip>
  );
};

export const MonoField = (props: MonoFieldProps): JSX.Element => {
  const { v, blank, ...rest } = props;
  const { web } = useConfig();

  // Missing values, including parser placeholders, but not zero values.
  if (isBlankValue(v)) {
    return (
      <Text as="span" fontSize="sm" fontFamily="mono" color="gray.500" {...rest}>
        {blank ?? web.text.noValue}
      </Text>
    );
  }

  return (
    <Text as="span" fontSize="sm" fontFamily="mono" {...rest}>
      {v}
    </Text>
  );
};

export const Active = (props: ActiveProps): JSX.Element => {
  const { isActive } = props;
  const color = useColorValue(['gray.500', 'green.500'], ['whiteAlpha.300', 'blackAlpha.500']);
  return (
    <If condition={isActive}>
      <Then>
        <DynamicIcon color={color[+isActive]} icon={{ fa: 'FaCheckCircle' }} />
      </Then>
      <Else>
        <DynamicIcon color={color[+isActive]} icon={{ md: 'MdCancel' }} />
      </Else>
    </If>
  );
};

export const Age = (props: AgeProps): JSX.Element => {
  const { inSeconds, ...rest } = props;
  const { web } = useConfig();
  const dayjsLocale = useDayjsLocale(web.locale);

  // Handle case where age is not available (e.g., MikroTik) - hide the field entirely
  if (inSeconds === null || isBlankValue(inSeconds) || inSeconds === -1) {
    return <></>;
  }

  const { relative, absolute } = formatAge(inSeconds, web.locale, dayjsLocale);
  return (
    <FocusableTooltip label={absolute} fontSize="sm" {...rest}>
      {relative}
    </FocusableTooltip>
  );
};

/**
 * A route's origin AS. A route whose AS path ends in an AS_SET has no single origin AS, and
 * the backend gives it AS 0, which would read as a real ASN: it shows `web.text.as_set_origin`
 * instead, with a tooltip that says why.
 */
export const OriginAS = (props: OriginASProps): JSX.Element => {
  const { asn, asSetOrigin = false, ...rest } = props;
  const { web } = useConfig();
  if (asSetOrigin) {
    return (
      <FocusableTooltip
        label={web.text.asSetOriginTooltip}
        fontSize="sm"
        fontFamily="mono"
        color="gray.500"
        {...rest}
      >
        {web.text.asSetOrigin}
      </FocusableTooltip>
    );
  }
  return <MonoField v={asn} {...rest} />;
};

export const Weight = (props: WeightProps): JSX.Element => {
  const { weight, winningWeight, ...rest } = props;
  const { web } = useConfig();
  const label =
    winningWeight === 'low' ? web.text.weightLowPreferred : web.text.weightHighPreferred;
  // A missing weight has nothing to explain: show the blank, as other plain values do.
  if (isBlankValue(weight)) {
    return <MonoField v={null} />;
  }
  return (
    <FocusableTooltip label={label} fontSize="sm" fontFamily="mono" {...rest}>
      {weight}
    </FocusableTooltip>
  );
};

export const ASPath = (props: ASPathProps): JSX.Element => {
  const { path, active, asnOrgs = {} } = props;
  const { web, constants } = useConfig();
  const color = useColorValue(
    // light: inactive, active
    ['blackAlpha.500', 'blackAlpha.500'],
    // dark: inactive, active
    ['whiteAlpha.600', 'blackAlpha.700'],
  );

  if (path.length === 0) {
    return <Marker label={web.text.asPathInternal} icon={{ ri: 'RiHome2Fill' }} />;
  }

  const paths = [] as JSX.Element[];

  path.forEach((asn, i) => {
    const asnStr = String(asn);
    const orgName = asnOrgs?.[asnStr]?.name;
    // "ASN - ORG", shared with the copy-to-clipboard text.
    const named = isBlankValue(orgName) ? null : formatAsnOrg(asnStr, orgName);
    const tooltipLabel = named ?? formatText(web.text.asPathAsn, { asn: asnStr });
    i !== 0 &&
      paths.push(
        <DynamicIcon
          icon={{ fa: 'FaChevronRight' }}
          // biome-ignore lint/suspicious/noArrayIndexKey: index makes sense in this case.
          key={`separator-${i}`}
          color={color[+active]}
          boxSize={5}
          px={2}
          display="inline-flex"
        />,
      );
    paths.push(
      <Tooltip
        showArrow
        content={tooltipLabel}
        positioning={{ placement: 'top' }}
        // biome-ignore lint/suspicious/noArrayIndexKey: index makes sense in this case.
        key={`as-tooltip-${asnStr}-${i}`}
      >
        <Link
          href={formatText(constants.asnLinkUrl, { asn: asnStr })}
          target="_blank"
          rel="noopener noreferrer"
          fontSize="sm"
          whiteSpace="pre"
          fontFamily="mono"
        >
          {asnStr}
        </Link>
      </Tooltip>,
    );
  });

  return <Flex>{paths}</Flex>;
};

export const NextHop = (props: NextHopProps): JSX.Element => {
  const { ip, asn, org, country, ...rest } = props;
  const { web } = useConfig();

  // "ASN - ORG", as the AS path tooltips show it. Shared with the copy-to-clipboard text.
  const tooltipLabel = formatAsnOrg(asn, org);
  // A missing next hop shows the blank, as other plain values do.
  const blank = isBlankValue(ip);
  const shown = blank ? web.text.noValue : ip;

  if (tooltipLabel === null) {
    // No enrichment data, just show the IP
    return (
      <Text
        as="span"
        fontSize="sm"
        fontFamily="mono"
        color={blank ? 'gray.500' : undefined}
        {...rest}
      >
        {shown}
      </Text>
    );
  }

  // Show tooltip with ASN - ORG format
  return (
    <Tooltip showArrow content={tooltipLabel} positioning={{ placement: 'top' }}>
      <Text
        as="span"
        fontSize="sm"
        fontFamily="mono"
        color={blank ? 'gray.500' : undefined}
        {...rest}
      >
        {shown}
      </Text>
    </Tooltip>
  );
};

export const Communities = (props: CommunitiesProps): JSX.Element => {
  const { communities, extended = false } = props;
  const { web } = useConfig();
  const bg = useColorValue('white', 'gray.900');
  const color = useOpposingColor(bg);

  return (
    <If condition={communities.length === 0}>
      <Then>
        <Marker
          label={extended ? web.text.noExtCommunities : web.text.noCommunities}
          icon={{ bs: 'BsQuestionCircleFill' }}
        />
      </Then>
      <Else>
        {/* Rendered while closed too, as Chakra UI v2's menu was. */}
        <Menu.Root lazyMount={false} unmountOnExit={false}>
          <Menu.Trigger>
            <DynamicIcon icon={{ cg: 'CgMoreO' }} />
          </Menu.Trigger>
          <Menu.Positioner>
            <Menu.Content
              p={3}
              bg={bg}
              minW={32}
              width="unset"
              color={color}
              boxShadow="2xl"
              textAlign="left"
              fontFamily="mono"
              fontWeight="normal"
              whiteSpace="pre-wrap"
            >
              {/* A community is listed once, so each key is unique even if a route repeats one (#654). */}
              {[...new Set(communities)].map(community => (
                <Text key={community} as="div">
                  {formatCommunity(community)}
                </Text>
              ))}
            </Menu.Content>
          </Menu.Positioner>
        </Menu.Root>
      </Else>
    </If>
  );
};

const _RPKIState: React.ForwardRefRenderFunction<HTMLDivElement, RPKIStateProps> = (
  props: RPKIStateProps,
  ref,
) => {
  const { active } = props;
  const state = rpkiStateIndex(props.state);
  const { web } = useConfig();
  const bg = useColorValue(
    [
      ['red.400', 'green.500', 'yellow.400', 'gray.500'],
      ['red.500', 'green.500', 'yellow.600', 'gray.600'],
    ],
    [
      ['red.300', 'green.300', 'yellow.300', 'gray.300'],
      ['red.500', 'green.600', 'yellow.600', 'gray.800'],
    ],
  );
  const color = useOpposingColor(bg[+active][state]);

  const icon = [
    { md: 'MdCancel' },
    { fa: 'FaCheckCircle' },
    { bi: 'BiError' },
    { bs: 'BsQuestionCircleFill' },
  ] as Record<string, string>[];

  return (
    <Tooltip
      showArrow
      positioning={{ placement: 'right' }}
      content={formatRPKIState(state, web.text)}
      bg={bg[+active][state]}
      color={color}
    >
      <Box ref={ref} boxSize={5}>
        <DynamicIcon icon={icon[state]} color={bg[+active][state]} />
      </Box>
    </Tooltip>
  );
};

export const RPKIState = forwardRef<HTMLDivElement, RPKIStateProps>(_RPKIState);

export const HideableField = (props: HideableFieldProps): JSX.Element => {
  const { v, ...rest } = props;

  // Hide the field entirely if the value is missing.
  if (isBlankValue(v)) {
    return <></>;
  }

  return (
    <Text as="span" fontSize="sm" fontFamily="mono" {...rest}>
      {v}
    </Text>
  );
};
