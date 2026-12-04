import { NativeSelect } from '@chakra-ui/react';
import { useConfig } from '~/context';
import { useStrf } from '~/hooks';

import type { NativeSelectFieldProps } from '@chakra-ui/react';

export const PageSelect = (props: NativeSelectFieldProps): JSX.Element => {
  const { web } = useConfig();
  const strF = useStrf();
  return (
    <NativeSelect.Root size="sm">
      <NativeSelect.Field aria-label={web.text.pageSize} {...props}>
        {[5, 10, 20, 30, 40, 50].map(count => (
          <option key={count} value={count}>
            {strF(web.text.pageSizeOption, { count })}
          </option>
        ))}
      </NativeSelect.Field>
      <NativeSelect.Indicator />
    </NativeSelect.Root>
  );
};
