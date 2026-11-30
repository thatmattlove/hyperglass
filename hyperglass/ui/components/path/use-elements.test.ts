import { expect, test } from 'vitest';
import { testConfig } from '~/__tests__/render';
import { buildElements } from './use-elements';

const text = testConfig.web.text;

const route = (as_path: number[]) =>
  ({ as_path }) as unknown as StructuredResponse['routes'][number];

test('buildElements - shares one node per ASN across paths', () => {
  const data = {
    routes: [route([65000, 174, 13335]), route([65000, 3356, 13335]), route([65000, 174, 13335])],
    asn_organizations: {},
  } as unknown as BGPStructuredOutput;
  const elements = [...buildElements({ asn: '65000', name: 'Lab' }, data, text)];
  const nodes = elements.filter(element => 'position' in element).map(element => element.id);
  const edges = elements.filter(element => 'source' in element).map(element => element.id);

  expect(nodes.sort()).toEqual(['13335', '174', '3356', '65000']);
  expect(edges.sort()).toEqual(['e174-13335', 'e3356-13335', 'e65000-174', 'e65000-3356']);
});

test('buildElements - skips traceroute hops whose ASN is missing or a parser placeholder', () => {
  const hop = (asn: string | null, org: string | null = null) => ({ asn, org });
  const data = {
    hops: [
      hop('174'),
      hop('None'),
      hop('null'),
      hop(''),
      hop(null),
      hop('IXP', 'null'),
      hop('13335'),
    ],
    asn_organizations: {},
  } as unknown as TracerouteStructuredOutput;
  const elements = [...buildElements({ asn: '65000', name: 'Lab' }, data, text)];
  const nodes = elements.filter(element => 'position' in element);

  expect(nodes.map(node => node.id).sort()).toEqual(['13335', '174', '65000', 'IXP-IXP']);
  expect(nodes.find(node => node.id === 'IXP-IXP')?.data?.name).toBe('IXP');
});

test('buildElements - labels a node by its ASN when its organisation is a placeholder', () => {
  const data = {
    routes: [route([65000, 174])],
    asn_organizations: { '174': { name: 'None' } },
  } as unknown as BGPStructuredOutput;
  const elements = [...buildElements({ asn: '65000', name: 'Lab' }, data, text)];
  const node = elements.find(element => element.id === '174');

  expect(node && 'data' in node ? node.data?.name : undefined).toBe('AS174');
});

test('buildElements - names unknown, private and exchange-point nodes with web.text (#651)', () => {
  const labels = { asPathAsn: 'SA {asn}', asPathIxp: 'PIX', asPathPrivate: 'Privé/inconnu' };
  const bgp = {
    routes: [route([65000, 174, 0])],
    asn_organizations: {},
  } as unknown as BGPStructuredOutput;
  const traceroute = {
    hops: [{ asn: 'IXP', org: null }],
    asn_organizations: {},
  } as unknown as TracerouteStructuredOutput;
  const name = (data: AllStructuredResponses, id: string) => {
    const node = [...buildElements({ asn: '65000', name: 'Lab' }, data, labels)].find(
      element => element.id === id,
    );
    return node && 'data' in node ? node.data?.name : undefined;
  };

  expect(name(bgp, '174')).toBe('SA 174');
  expect(name(bgp, '0')).toBe('Privé/inconnu');
  expect(name(traceroute, 'IXP-PIX')).toBe('PIX');
});
