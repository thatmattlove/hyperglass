import type { Directive, DirectiveSelect, Link, Menu } from './config';
import type { FormData, StringQueryResponse } from './data';

export function isString(a: unknown): a is string {
  return typeof a === 'string';
}

/**
 * Type Guard to determine if an argument is an object, e.g. `{}` (`Record<string, unknown>`).
 * Maintains type of object if a type argument is provided.
 */
export function isObject<T extends unknown = unknown>(
  obj: unknown,
): obj is { [P in keyof T]: T[P] } {
  return typeof obj === 'object' && obj !== null && !Array.isArray(obj);
}

/** Determine if structured output is a BGP route table. */
export function isBGPOutput(output: unknown): output is StructuredResponse {
  return isObject(output) && Array.isArray((output as { routes?: unknown }).routes);
}

/** Determine if structured output is a traceroute. */
export function isTracerouteOutput(output: unknown): output is TracerouteResult {
  return isObject(output) && Array.isArray((output as { hops?: unknown }).hops);
}

export function isBGPStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: StructuredResponse } {
  return isObject(data) && 'output' in data && isBGPOutput(data.output);
}

export function isTracerouteStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: TracerouteResult } {
  return isObject(data) && 'output' in data && isTracerouteOutput(data.output);
}

export function isStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: AllStructuredResponses } {
  return isBGPStructuredOutput(data) || isTracerouteStructuredOutput(data);
}

export function isStringOutput(data: unknown): data is StringQueryResponse {
  return (
    isObject(data) && 'output' in data && typeof (data as { output: unknown }).output === 'string'
  );
}

/**
 * Determine if a form field name is a valid form key name.
 */
export function isQueryField(field: string): field is keyof FormData {
  return ['queryLocation', 'queryType', 'queryTarget'].includes(field);
}

/**
 * Determine if a directive is a select directive.
 */
export function isSelectDirective(directive: Directive): directive is DirectiveSelect {
  return directive.fieldType === 'select';
}

export function isLink(item: Link | Menu): item is Link {
  return 'url' in item;
}

export function isMenu(item: Link | Menu): item is Menu {
  return 'content' in item;
}
