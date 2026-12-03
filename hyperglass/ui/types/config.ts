import type * as Schema from './generated';

export type ParsedDataField = [string, keyof Route, 'left' | 'right' | 'center' | null];

// The backend types a directive's options and variables as plain objects. These
// are the fields the UI reads from them.
export type DirectiveOption = {
  name: string;
  value: string;
  description: string | null;
};

export type DirectiveVariable = {
  id: string;
  name: string;
  required: boolean;
  options: DirectiveOption[];
};

export type Directive = Omit<Schema.UIDirective, 'options' | 'variables'> & {
  options: DirectiveOption[] | null;
  variables: DirectiveVariable[];
};

export type DirectiveSelect = Directive & { options: DirectiveOption[] };

export type Device = Omit<Schema.UILocation, 'directives'> & { directives: Directive[] };

export type DeviceGroup = Omit<Schema.UIDevices, 'locations'> & { locations: Device[] };

/** The UI parameters in `hyperglass.json`. */
export type Config = Omit<Schema.UIParameters, 'devices' | 'parsedDataFields'> & {
  devices: DeviceGroup[];
  parsedDataFields: ParsedDataField[];
};

export interface Favicon {
  rel: string | null;
  dimensions: [number, number];
  image_format: string;
  prefix: string;
}

export type ThemeConfig = Schema.Theme;
export type Content = Schema.UIContent;
export type Text = Schema.Text;
export type Web = Schema.WebPublic;
export type Greeting = Schema.Greeting;
export type Logo = Schema.LogoPublic;
export type Link = Schema.Link;
export type Menu = Schema.Menu;
export type Highlight = Schema.HighlightPattern;
