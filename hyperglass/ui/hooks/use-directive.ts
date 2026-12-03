import { useMemo } from 'react';
import { useShallow } from 'zustand/react/shallow';
import { useFormState } from './use-form-state';

import type { Directive } from '~/types';

export function useDirective(): Nullable<Directive> {
  const { getDirective, form, filtered } = useFormState(
    useShallow(({ getDirective, form, filtered }) => ({ getDirective, form, filtered })),
  );

  return useMemo<Nullable<Directive>>(() => {
    if (form.queryType === '') {
      return null;
    }
    const directive = getDirective();
    return directive;
    // form.queryType and filtered.types also trigger a re-run: getDirective() reads them
    // from the store. The offered directive changes with the locations, for example
    // whether it takes several targets.
  }, [form.queryType, filtered.types, getDirective]);
}
