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

export function isStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: AllStructuredResponses } {
  if (!isObject(data) || !('output' in data) || !isObject(data.output)) {
    return false;
  }
  return 'routes' in data.output || 'hops' in data.output;
}

export function isBGPStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: StructuredResponse } {
  return isStructuredOutput(data) && 'routes' in data.output;
}

export function isTracerouteStructuredOutput(
  data: unknown,
): data is QueryResponse & { output: TracerouteResult } {
  return isStructuredOutput(data) && 'hops' in data.output;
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
