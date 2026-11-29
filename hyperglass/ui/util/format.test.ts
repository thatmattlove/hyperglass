import { describe, expect, it } from 'vitest';
import {
  formatAsnOrg,
  formatCommunity,
  formatRPKIState,
  isBlankValue,
  rpkiStateIndex,
} from './format';

const rpkiText = {
  rpkiInvalid: 'Invalid',
  rpkiValid: 'Valid',
  rpkiUnknown: 'No ROAs Exist',
  rpkiUnverified: 'Not Verified',
};

describe('isBlankValue', () => {
  it.each([null, undefined, '', '   ', 'None', 'null'])('treats %j as blank', value => {
    expect(isBlankValue(value)).toBe(true);
  });

  it.each([0, '0', 'IXP', '2001:db8::1', false])('keeps %j', value => {
    expect(isBlankValue(value)).toBe(false);
  });
});

describe('formatAsnOrg', () => {
  it('joins the ASN and the organisation', () => {
    expect(formatAsnOrg(64496, 'Example Networks')).toBe('64496 - Example Networks');
  });

  it('drops an AS prefix from the ASN', () => {
    expect(formatAsnOrg('AS64496', 'Example Networks')).toBe('64496 - Example Networks');
  });

  it('drops an AS prefix from an exchange point', () => {
    expect(formatAsnOrg('ASIXP', 'Example IX')).toBe('IXP - Example IX');
  });

  it.each(['ASTRA', 'AS', 'AS-SET-EXAMPLE'])('keeps the label %j, which is not an ASN', label => {
    expect(formatAsnOrg(label, null)).toBe(label);
  });

  it('keeps an exchange point', () => {
    expect(formatAsnOrg('IXP', 'Example IX')).toBe('IXP - Example IX');
  });

  it.each([null, undefined, '', 'None', 'null'])('leaves out a %j organisation', org => {
    expect(formatAsnOrg('AS64496', org)).toBe('64496');
  });

  it.each([null, undefined, '', 'None', 'null'])('leaves out a %j ASN', asn => {
    expect(formatAsnOrg(asn, 'Example Networks')).toBe('Example Networks');
  });

  it('returns null when both are missing', () => {
    expect(formatAsnOrg('None', null)).toBeNull();
  });
});

describe('rpkiStateIndex', () => {
  it.each([0, 1, 2, 3])('keeps state %d', state => {
    expect(rpkiStateIndex(state)).toBe(state);
  });

  it.each([-1, 4, 7, 1.5, null, undefined, '1'])('treats %j as unverified', state => {
    expect(rpkiStateIndex(state)).toBe(3);
  });
});

describe('formatRPKIState', () => {
  it.each([
    [0, 'Invalid'],
    [1, 'Valid'],
    [2, 'No ROAs Exist'],
    [3, 'Not Verified'],
  ])('labels state %d', (state, label) => {
    expect(formatRPKIState(state, rpkiText)).toBe(label);
  });

  it.each([7, -1, null, undefined])('labels an unknown state %j as unverified', state => {
    expect(formatRPKIState(state, rpkiText)).toBe('Not Verified');
  });
});

describe('formatCommunity', () => {
  it('shows a plain community as is', () => {
    expect(formatCommunity('64496:100')).toBe('64496:100');
  });

  it('shows a named community as code - name', () => {
    expect(formatCommunity('64496:100,customer')).toBe('64496:100 - customer');
  });

  it('ends the name at a second comma, as the table always has', () => {
    expect(formatCommunity('64496:100,a,b')).toBe('64496:100 - a');
  });
});
