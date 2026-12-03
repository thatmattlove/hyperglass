export declare global {
  // @types/react 19 keeps JSX on `React.JSX`. TypeScript 5.9 no longer treats
  // that as the global `JSX` namespace, and the UI still annotates `JSX.Element`.
  namespace JSX {
    type ElementType = React.JSX.ElementType;
    interface Element extends React.JSX.Element {}
    interface ElementClass extends React.JSX.ElementClass {}
    interface ElementAttributesProperty extends React.JSX.ElementAttributesProperty {}
    interface ElementChildrenAttribute extends React.JSX.ElementChildrenAttribute {}
    type LibraryManagedAttributes<C, P> = React.JSX.LibraryManagedAttributes<C, P>;
    interface IntrinsicAttributes extends React.JSX.IntrinsicAttributes {}
    interface IntrinsicClassAttributes<T> extends React.JSX.IntrinsicClassAttributes<T> {}
    interface IntrinsicElements extends React.JSX.IntrinsicElements {}
  }

  type Dict<T = string> = Record<string, T>;

  type ValueOf<T> = T[keyof T];

  type Nullable<T> = T | null;

  type Get<T, K extends keyof T> = T[K];

  type Swap<T, K extends keyof T, V> = Record<K, V> & Omit<T, K>;

  type ArrayElement<ArrayType extends readonly unknown[]> =
    ArrayType extends readonly (infer ElementType)[] ? ElementType : never;

  type RPKIState = 0 | 1 | 2 | 3;

  type ResponseLevel = 'success' | 'warning' | 'error' | 'danger';

  // Structured query output, generated from the backend models.
  type Route = import('./generated').BGPRoute;

  type TracerouteHop = import('./generated').TracerouteHop;

  type TracerouteResult = import('./generated').TracerouteResult;

  type StructuredResponse = import('./generated').BGPRouteTable;

  type RouteField = { [K in keyof Route]: Route[K] };

  type TracerouteHopField = { [K in keyof TracerouteHop]: TracerouteHop[K] };

  type AllStructuredResponses = StructuredResponse | TracerouteResult;

  /**
   * A query response, or an error response in the same shape. Only successful
   * responses have `refresh_in`, which is `null` when forced refresh is disabled.
   */
  type QueryResponse = Omit<
    import('./generated').QueryResponse,
    'level' | 'output' | 'refresh_in'
  > & {
    level: ResponseLevel;
    output: string | AllStructuredResponses;
    refresh_in?: number | null;
  };

  type RequiredProps<T> = { [P in keyof T]-?: Exclude<T[P], undefined> };

  declare namespace NodeJS {
    export interface ProcessEnv {
      hyperglass: { favicons: import('./config').Favicon[]; version: string };
      buildId: string;
      UI_PARAMS: import('./config').Config;
    }
  }
}

declare module 'hyperglass.json' {
  type Config = import('./config').Config;
  export default Config;
}

declare module 'react' {
  // Enable generic typing with forwardRef.
  function forwardRef<T, P = {}>(
    render: (props: P, ref: React.Ref<T>) => React.ReactElement | null,
  ): (props: P & React.RefAttributes<T>) => React.ReactElement | null;
}
