import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import '@testing-library/jest-dom';
import { HyperglassContext } from '~/context';
import { useDevice } from './use-device';

import type { Config, DeviceGroup } from '~/types';

interface TestComponentProps {
  deviceId: string;
}

const DEVICES = [
  {
    group: 'Test Group',
    locations: [{ id: 'test1', name: 'Test 1' }],
  },
] as DeviceGroup[];

const TestComponent = (props: TestComponentProps): JSX.Element => {
  const { deviceId } = props;
  const getDevice = useDevice();
  const device = getDevice(deviceId);

  return <div>{device?.name}</div>;
};

describe('useDevice Hook', () => {
  it('should get the device by ID', () => {
    const { queryByText } = render(
      <HyperglassContext.Provider value={{ devices: DEVICES } as unknown as Config}>
        <TestComponent deviceId="test1" />
      </HyperglassContext.Provider>,
    );
    expect(queryByText('Test 1')).toBeInTheDocument();
  });
});
