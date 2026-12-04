import { Image, Skeleton } from '@chakra-ui/react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useConfig } from '~/context';
import { useColorValue } from '~/hooks';

import type { ImageProps } from '@chakra-ui/react';

/**
 * Custom hook to handle loading the user's logo, errors loading the logo, and color mode changes.
 */
function useLogo(): [string, () => void] {
  const { web } = useConfig();
  const { darkFormat, lightFormat } = web.logo;

  const src = useColorValue(`/images/light${darkFormat}`, `/images/dark${lightFormat}`);

  // Use the Hyperglass logo if the user's logo cannot be loaded.
  const [fallback, setSource] = useState<string | null>(null);

  // If the user image cannot be loaded, log an error to the console and set the fallback image.
  const setFallback = useCallback(() => {
    console.warn(`Error loading image from '${src}'`);
    setSource('/images/hyperglass-light.svg');
  }, [src]);

  // Only return the fallback image if it's been set.
  return useMemo(() => [fallback ?? src, setFallback], [fallback, setFallback, src]);
}

export const Logo = (props: ImageProps): JSX.Element => {
  const { web } = useConfig();
  const { width } = web.logo;

  const skeletonA = useColorValue('whiteSolid.100', 'blackSolid.800');
  const skeletonB = useColorValue('light.500', 'dark.500');

  const [source, setFallback] = useLogo();

  // Chakra UI v3's `Image` has no `fallback`. Load the logo first, as Chakra UI v2's
  // `Image` did, and show the skeleton until it has loaded.
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    setLoaded(false);
    const image = new window.Image();
    image.onload = () => setLoaded(true);
    image.onerror = setFallback;
    image.src = source;
    return () => {
      image.onload = null;
      image.onerror = null;
    };
  }, [source, setFallback]);

  if (!loaded) {
    // Stands in for the logo while it loads, or if it fails to, so it carries the
    // logo's text alternative.
    return (
      <Skeleton
        role="img"
        aria-label={web.text.title}
        loading
        borderRadius="md"
        css={{ '--start-color': `colors.${skeletonA}`, '--end-color': `colors.${skeletonB}` }}
        width={{ base: 64, lg: 80 }}
        height={{ base: 12, lg: 16 }}
      />
    );
  }

  return (
    <Image
      src={source}
      alt={web.text.title}
      onError={setFallback}
      maxW={{ base: '100%', md: width }}
      width="auto"
      css={{
        userDrag: 'none',
        userSelect: 'none',
        msUserSelect: 'none',
        MozUserSelect: 'none',
        WebkitUserDrag: 'none',
        WebkitUserSelect: 'none',
      }}
      {...props}
    />
  );
};
