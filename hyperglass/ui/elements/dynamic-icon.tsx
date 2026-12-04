import { Icon as ChakraIcon, chakra } from '@chakra-ui/react';
import dynamic from 'next/dynamic';
import { type ComponentType, memo, useMemo } from 'react';
import isEqual from 'react-fast-compare';

import type { IconProps as ChakraIconProps } from '@chakra-ui/react';
import type { TooltipProps } from './tooltip';

interface IconMap {
  [library: string]: string;
}

interface DynamicIconProps extends Omit<ChakraIconProps, 'icon'> {
  icon: IconMap;
}

interface ErrorIconProps {
  message: string;
}

interface IconErrorConstructor {
  original: IconMap;
  library: string;
  iconName: string;
}

/**
 * Extend builtin `Error` for easier handling of icon rendering errors.
 */
class IconError extends Error {
  /**
   * Original family → icon mapping object.
   */
  original: IconMap;
  /**
   * Determined family/icon library.
   */
  library: string;
  /**
   * Determined icon name.
   */
  iconName: string;

  constructor({ original, library, iconName }: IconErrorConstructor) {
    super();
    this.original = original;
    this.library = library;
    this.iconName = iconName;
    this.stack += `\nOriginal object: '${JSON.stringify(this.original)}'`;
  }

  get message(): string {
    return `No icon matches 'react-icons/${this.library}/${this.iconName}'`;
  }
}

/**
 * Derive `react-icons` icon family → icon name mapping with proper capitalization. Also handles
 * existence (or not) of the family prefix.
 * @param iconObj Family to icon name mapping.
 *
 * @example
 * ```js
 * iconPath({ fa: 'FaPlus' });
 * iconPath({ fa: 'faplus' });
 * iconPath({ fa: 'plus' });
 * // all return → ['fa', 'FaPlus']
 * ```
 * @returns
 */
/**
 * react-icons 5 publishes one export per family and no pattern that a template
 * import can match. Each family stays a separate chunk.
 */
const iconLibraries = {
  ai: () => import('react-icons/ai'),
  bi: () => import('react-icons/bi'),
  bs: () => import('react-icons/bs'),
  cg: () => import('react-icons/cg'),
  ci: () => import('react-icons/ci'),
  di: () => import('react-icons/di'),
  fa: () => import('react-icons/fa'),
  fa6: () => import('react-icons/fa6'),
  fc: () => import('react-icons/fc'),
  fi: () => import('react-icons/fi'),
  gi: () => import('react-icons/gi'),
  go: () => import('react-icons/go'),
  gr: () => import('react-icons/gr'),
  hi: () => import('react-icons/hi'),
  hi2: () => import('react-icons/hi2'),
  im: () => import('react-icons/im'),
  io: () => import('react-icons/io'),
  io5: () => import('react-icons/io5'),
  lia: () => import('react-icons/lia'),
  lu: () => import('react-icons/lu'),
  md: () => import('react-icons/md'),
  pi: () => import('react-icons/pi'),
  ri: () => import('react-icons/ri'),
  rx: () => import('react-icons/rx'),
  si: () => import('react-icons/si'),
  sl: () => import('react-icons/sl'),
  tb: () => import('react-icons/tb'),
  tfi: () => import('react-icons/tfi'),
  ti: () => import('react-icons/ti'),
  vsc: () => import('react-icons/vsc'),
  wi: () => import('react-icons/wi'),
};

function loadIconLibrary(library: string): Promise<Record<string, ComponentType>> {
  const load = iconLibraries[library as keyof typeof iconLibraries];
  if (load === undefined) {
    return Promise.reject(new Error(`Cannot find module 'react-icons/${library}'`));
  }
  return load() as unknown as Promise<Record<string, ComponentType>>;
}

function iconPath(iconObj: IconMap): [string, string] {
  // Capitalize the first character of a string.
  const capitalizeFirst = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

  // Get the first object key.
  const [familyKey] = Object.keys(iconObj);
  // Capitalize the family name.
  const family = capitalizeFirst(familyKey!);
  // Get the icon name.
  const initialName = iconObj[familyKey!];
  // Capitalize the icon name. If `faplus` is provided, it will now be `Faplus`.
  let name = capitalizeFirst(initialName!);
  // Create a regex pattern to determine if the family name is in the icon name. If `name` is
  // `Faplus`, this will be true.
  const familyPattern = new RegExp(`^${family}`, 'g');

  if (name.match(familyPattern)) {
    // If the icon name contains the family name, remove it and capitalize the result. If `name`
    // was `Faplus`, it is now `Plus`.
    name = capitalizeFirst(name.replace(familyPattern, ''));
  }
  // Return a tuple of [family, icon name], i.e. [fa, FaPlus].
  return [family.toLowerCase(), `${family}${name}`];
}

/**
 * Generic error icon to indicate that there was a problem dynamically importing or otherwise
 * rendering the dynamic icon. Wraps generic icon in a tooltip that provides more detail. This
 * is dynamically imported at render time in an effort to reduce load times.
 *
 * @param props Error message to be displayed.
 */
const ErrorIcon = (props: ErrorIconProps): JSX.Element => {
  const Tooltip = dynamic<TooltipProps>(() => import('./tooltip').then(m => m.Tooltip));
  return (
    <Tooltip showArrow bg="red.500" content={props.message}>
      <chakra.span boxSize={8} color="red.500" p={1} textAlign="center">
        &#9888;
      </chakra.span>
    </Tooltip>
  );
};

const _DynamicIcon = (props: DynamicIconProps): JSX.Element => {
  const { icon: iconObj, ...rest } = props;
  // Create a string representation of the icon family and name mapping for memoization.
  const key = Object.entries(iconObj).flat().join('--');
  try {
    // biome-ignore lint/correctness/useHookAtTopLevel: the hook runs on every render; the try block only catches icon errors.
    const [library, iconName] = useMemo(() => {
      return iconPath(iconObj);
    }, [key]);

    if (!library || !iconName) {
      // If either the library or icon name are falsy, error out.
      throw new IconError({ original: iconObj, iconName, library });
    }
    // Create a memoized version of the imported component, to update only when the computed
    // family/icon names are changed. Attempt to dynamically import icon from formatted
    // library/icon name.

    // biome-ignore lint/correctness/useHookAtTopLevel: the hook runs on every render; the try block only catches icon errors.
    const Component = useMemo(
      () =>
        dynamic(() =>
          loadIconLibrary(library)
            .then(i => {
              if (!(iconName in i)) {
                // If the icon name doesn't exist in the module, error out.
                throw new IconError({ original: iconObj, iconName, library });
              }
              // Otherwise, return the imported icon.
              return i[iconName as keyof typeof i];
            })
            .catch(error => {
              // Handle any error that occurs during dynamic import.
              console.error(error);
              // biome-ignore lint/correctness/noComponentHookFactories: the fallback is created once per failed import and memoized.
              const CaughtError = (): JSX.Element => <ErrorIcon message={String(error)} />;
              return CaughtError;
            }),
        ),
      [library, iconName],
    );

    // Return a Chakra-UI icon instance with the imported icon.
    return <ChakraIcon as={Component} {...rest} />;
  } catch (error) {
    // Handle any other uncaught errors.
    console.error(error);
    return <ErrorIcon message={String(error)} />;
  }
};

/**
 * Dynamically import a `react-icons` icon by name and wrap it in a Chakra-UI icon component.
 *
 * @param props Icon family to icon name mapping.
 *
 * @throws An error icon is produced if there is any error during the dynamic import process. A
 * console message is also displayed with additional details.
 *
 * @example
 * ```js
 * <>
 *   <Icon icon={{ fa: 'FaPlus' }} />
 *   // This also works:
 *   <Icon icon={{ fa: 'plus' }} />
 * </>
 * ```
 */
export const DynamicIcon = memo(_DynamicIcon, isEqual);
export default DynamicIcon;
