import { Box, Button, HStack, VisuallyHidden } from '@chakra-ui/react';
import { useMemo } from 'react';
import { useFormContext } from 'react-hook-form';
import { components } from 'react-select';
import { create } from 'zustand';
import { Select } from '~/components';
import { isSingleValue } from '~/components/select';
import { useFormSelections, useFormState } from '~/hooks';

import type { MenuListProps } from 'react-select';
import type { SelectOnChange } from '~/components/select';
import type { OnChangeArgs, OptionGroup, OptionsOrGroup, SingleOption } from '~/types';

type QueryTypeOption = SingleOption<{ group?: string }>;

interface QueryTypeProps {
  onChange: (f: OnChangeArgs) => void;
  label: string;
}

type UserFilter = {
  selected: string;
  setSelected(n: string): void;
  filter(candidate: QueryTypeOption, input: string): boolean;
};

function sorter<T extends QueryTypeOption | OptionGroup<QueryTypeOption>>(a: T, b: T): number {
  return a.label < b.label ? -1 : a.label > b.label ? 1 : 0;
}

const useFilter = create<UserFilter>((set, get) => ({
  selected: '',
  setSelected(newValue: string) {
    set(() => ({ selected: newValue }));
  },
  filter(candidate, input): boolean {
    const { label, data } = candidate;
    const group = data?.group ?? null;

    if (input && (label || group)) {
      const search = input.toLowerCase();
      if (group) {
        return label.toLowerCase().indexOf(search) > -1 || group.toLowerCase().indexOf(search) > -1;
      }
      return label.toLowerCase().indexOf(search) > -1;
    }
    const { selected } = get();
    if (selected !== '' && selected === group) {
      return true;
    }
    if (selected === '') {
      return true;
    }
    return false;
  },
}));

function useOptions() {
  const filtered = useFormState(s => s.filtered);
  return useMemo((): OptionsOrGroup<QueryTypeOption> => {
    const groupNames = new Set(
      filtered.types.filter(t => t.groups.length > 0).flatMap(t => t.groups),
    );
    const optGroups: OptionGroup<QueryTypeOption>[] = Array.from(groupNames).map(group => ({
      label: group,
      options: filtered.types
        .filter(t => t.groups.includes(group))
        .map(t => ({ label: t.name, value: t.id, group }))
        .sort(sorter),
    }));

    const noGroups: OptionGroup<QueryTypeOption> = {
      label: '',
      options: filtered.types
        .filter(t => t.groups.length === 0)
        .map(t => ({ label: t.name, value: t.id, group: '' }))
        .sort(sorter),
    };

    return [noGroups, ...optGroups].sort(sorter);
  }, [filtered.types]);
}

interface GroupFilterProps {
  value: string;
  checked: boolean;
  onSelect(value: string): void;
  children: React.ReactNode;
}

/**
 * One group filter: a radio input, visually hidden, and the button that shows it, hidden
 * from assistive technology, as Chakra UI v2's `useRadio` built them.
 */
const GroupFilter = (props: GroupFilterProps): JSX.Element => {
  const { value, checked, onSelect, children } = props;
  return (
    <Box as="label">
      <VisuallyHidden
        as="input"
        // @ts-expect-error `VisuallyHidden` is typed as a span, but renders `as`.
        type="radio"
        name="queryGroup"
        value={value}
        checked={checked}
        onChange={() => onSelect(value)}
      />
      <Button
        aria-hidden
        data-checked={checked ? '' : undefined}
        onClick={() => onSelect(value)}
        variant={checked ? 'solid' : 'outline'}
        colorPalette="gray"
        size="sm"
      >
        {children}
      </Button>
    </Box>
  );
};

const MenuList = (props: MenuListProps<QueryTypeOption, boolean>): JSX.Element => {
  const { children, ...rest } = props;
  const filtered = useFormState(s => s.filtered);
  const selected = useFilter(state => state.selected);
  const setSelected = useFilter(state => state.setSelected);

  return (
    <components.MenuList {...rest}>
      {filtered.groups.length > 0 && (
        <HStack pt={4} px={2} zIndex={2} role="radiogroup">
          <GroupFilter value="" checked={selected === ''} onSelect={setSelected}>
            None
          </GroupFilter>
          {filtered.groups.map(value => {
            return (
              <GroupFilter
                key={value}
                value={value}
                checked={selected === value}
                onSelect={setSelected}
              >
                {value}
              </GroupFilter>
            );
          })}
        </HStack>
      )}
      {children}
    </components.MenuList>
  );
};

export const QueryType = (props: QueryTypeProps): JSX.Element => {
  const { onChange, label } = props;
  const {
    formState: { errors },
  } = useFormContext();
  const setSelection = useFormState(s => s.setSelection);
  const selections = useFormSelections<QueryTypeOption>();
  const setFormValue = useFormState(s => s.setFormValue);
  const options = useOptions();
  const { filter } = useFilter(); // Intentionally re-render on any changes

  const handleChange: SelectOnChange<QueryTypeOption> = e => {
    let value = '';
    if (isSingleValue(e)) {
      setSelection<QueryTypeOption>('queryType', e);
      value = e.value;
    } else {
      setFormValue('queryType', '');
      setSelection<QueryTypeOption>('queryType', null);
    }
    onChange({ field: 'queryType', value });
  };

  return (
    <Select<QueryTypeOption>
      name="queryType"
      options={options}
      aria-label={label}
      filterOption={filter}
      onChange={handleChange}
      components={{ MenuList }}
      isError={'queryType' in errors}
      value={selections.queryType}
    />
  );
};
