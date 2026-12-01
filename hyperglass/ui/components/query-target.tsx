import {
  Button,
  HStack,
  IconButton,
  Input,
  InputGroup,
  InputRightElement,
  Stack,
  Text,
} from '@chakra-ui/react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { components } from 'react-select';
import { Select } from '~/components';
import { isSingleValue } from '~/components/select';
import { useConfig } from '~/context';
import { DynamicIcon } from '~/elements';
import { useDirective, useFormState, useStrf } from '~/hooks';
import { isSelectDirective } from '~/types';
import { UserIP } from './user-ip';

import { type UseFormRegister, useFormContext } from 'react-hook-form';
import type { GroupBase, MultiValueRemoveProps, OptionProps } from 'react-select';
import type { SelectOnChange } from '~/components/select';
import type { Directive, FormData, OnChangeArgs, SingleOption } from '~/types';

type OptionWithDescription = SingleOption<{ description: string | null }>;

interface QueryTargetProps {
  name: string;
  placeholder: string;
  onChange(e: OnChangeArgs): void;
  register: UseFormRegister<FormData>;
}

function buildOptions(directive: Nullable<Directive>): OptionWithDescription[] {
  if (directive !== null && isSelectDirective(directive)) {
    return directive.options.map(o => ({
      value: o.value,
      label: o.name,
      data: { description: o.description },
    }));
  }
  return [];
}

const Option = (props: OptionProps<OptionWithDescription, boolean>) => {
  const { label, data } = props;
  return (
    <components.Option<OptionWithDescription, boolean, GroupBase<OptionWithDescription>> {...props}>
      <Text as="span">{label}</Text>
      <br />
      <Text fontSize="xs" as="span">
        {data.data?.description}
      </Text>
    </components.Option>
  );
};

/**
 * A selected option's remove button, named from the configured text instead of the
 * select's own English name.
 */
const MultiValueRemove = (props: MultiValueRemoveProps<OptionWithDescription, true>) => {
  const { web } = useConfig();
  const strF = useStrf();
  return (
    <components.MultiValueRemove
      {...props}
      innerProps={{
        ...props.innerProps,
        'aria-label': strF(web.text.removeTarget, { target: props.data.label }),
      }}
    />
  );
};

const inputStyle = {
  bg: 'white',
  color: 'gray.400',
  borderRadius: 'md',
  borderColor: 'gray.100',
  _placeholder: { color: 'gray.600' },
  _dark: {
    bg: 'blackSolid.800',
    color: 'whiteAlpha.800',
    borderColor: 'whiteAlpha.50',
    _placeholder: { color: 'whiteAlpha.700' },
  },
};

export const QueryTarget = (props: QueryTargetProps): JSX.Element => {
  const { name, register, onChange, placeholder } = props;

  const { web, maxTargets } = useConfig();
  const strF = useStrf();
  const displayTarget = useFormState(s => s.target.display);
  const setTarget = useFormState(s => s.setTarget);
  const queryTarget = useFormState(s => s.form.queryTarget);
  const directive = useDirective();
  const {
    formState: { errors },
  } = useFormContext<FormData>();

  const options = useMemo(() => buildOptions(directive), [directive]);
  const isSelect = useMemo(() => directive !== null && isSelectDirective(directive), [directive]);
  // Whether the query type takes several targets: in each selected location (#576).
  const multiple = directive?.multiple === true;
  // Show the store's target, so a target the store clears (another location's options
  // don't offer it) isn't still shown as selected, and one set from a link is.
  const selected = useMemo(
    () => options.find(o => queryTarget.includes(o.value)) ?? null,
    [options, queryTarget],
  );
  // Several selected options, in the order they were selected.
  const selectedMany = useMemo(
    () =>
      queryTarget.flatMap(value => {
        const option = options.find(o => o.value === value);
        return option === undefined ? [] : [option];
      }),
    [options, queryTarget],
  );

  // Several text targets: one input each, and at least one input.
  const rows = queryTarget.length === 0 ? [''] : queryTarget;
  const inputs = useRef<(HTMLInputElement | null)[]>([]);
  const addButton = useRef<HTMLButtonElement>(null);
  // The input to focus once the rows change: the added one, or the one after the
  // removed one (else the one before it).
  const [focusRow, setFocusRow] = useState<number | null>(null);
  useEffect(() => {
    if (focusRow === null) {
      return;
    }
    setFocusRow(null);
    (inputs.current[focusRow] ?? addButton.current)?.focus();
  }, [focusRow, rows.length]);

  const targetName = (index: number): string =>
    strF(web.text.targetNumber, { field: web.text.queryTarget, number: index + 1 });

  function setTargets(targets: string[]): void {
    // The same cap the backend enforces. A longer list is not offered.
    const capped = targets.slice(0, maxTargets);
    setTarget({ display: capped.join(', ') });
    onChange({ field: name, value: capped });
  }

  function handleInputChange(e: React.ChangeEvent<HTMLInputElement>): void {
    setTarget({ display: e.target.value });
    onChange({ field: name, value: [e.target.value] });
  }

  const handleSelectChange: SelectOnChange<OptionWithDescription> = e => {
    if (isSingleValue(e)) {
      onChange({ field: name, value: e.value });
      setTarget({ display: e.value });
    } else {
      // Cleared: remove the target, as the query type select does with its value.
      onChange({ field: name, value: [] });
      setTarget({ display: '' });
    }
  };

  const handleMultiSelectChange: SelectOnChange<OptionWithDescription, true> = e => {
    setTargets(e.map(option => option.value));
  };

  const handleUserIPChange = (target: string): void => {
    setTarget({ display: target });
    onChange({ field: name, value: target });
  };

  function changeRow(index: number, value: string): void {
    setTargets(rows.map((row, i) => (i === index ? value : row)));
  }

  function addRow(): void {
    setTargets([...rows, '']);
    setFocusRow(rows.length);
  }

  function removeRow(index: number): void {
    const next = rows.filter((_, i) => i !== index);
    setTargets(next);
    setFocusRow(Math.min(index, next.length - 1));
  }

  let field: JSX.Element;
  if (isSelect && multiple) {
    field = (
      <Select<OptionWithDescription, true>
        isMulti
        name={name}
        // The field's label is for this ID, which names the combobox.
        inputId={name}
        options={options}
        value={selectedMany}
        components={{ Option, MultiValueRemove }}
        onChange={handleMultiSelectChange}
        isOptionDisabled={option =>
          selectedMany.length >= maxTargets &&
          !selectedMany.some(selected => selected.value === option.value)
        }
        isError={'queryTarget' in errors}
      />
    );
  } else if (isSelect) {
    field = (
      <Select<OptionWithDescription, false>
        name={name}
        // The field's label is for this ID, which names the combobox.
        inputId={name}
        options={options}
        value={selected}
        components={{ Option }}
        onChange={handleSelectChange}
        isError={'queryTarget' in errors}
      />
    );
  } else if (multiple) {
    field = (
      <Stack spacing={2} w="100%" role="group" aria-label={web.text.queryTarget}>
        {rows.map((row, index) => (
          // Rows have no identity of their own: the values are the store's.
          // biome-ignore lint/suspicious/noArrayIndexKey: see above.
          <HStack key={index} spacing={2}>
            <InputGroup size="lg">
              <Input
                {...inputStyle}
                ref={element => {
                  inputs.current[index] = element;
                }}
                id={`${name}-${index}`}
                value={row}
                aria-label={targetName(index)}
                placeholder={placeholder}
                name="queryTargetDisplay"
                onChange={e => changeRow(index, e.target.value)}
              />
              <InputRightElement w="max-content" pr={2}>
                <UserIP setTarget={value => changeRow(index, value)} />
              </InputRightElement>
            </InputGroup>
            {rows.length > 1 && (
              <IconButton
                size="lg"
                variant="ghost"
                aria-label={strF(web.text.removeTarget, { target: targetName(index) })}
                title={strF(web.text.removeTarget, { target: targetName(index) })}
                icon={<DynamicIcon icon={{ fa: 'FaTimes' }} />}
                onClick={() => removeRow(index)}
              />
            )}
          </HStack>
        ))}
        {rows.length < maxTargets && (
          <Button
            ref={addButton}
            size="sm"
            variant="ghost"
            alignSelf="flex-start"
            leftIcon={<DynamicIcon icon={{ fa: 'FaPlus' }} />}
            onClick={addRow}
          >
            {strF(web.text.addTarget, { field: web.text.queryTarget })}
          </Button>
        )}
      </Stack>
    );
  } else {
    field = (
      <InputGroup size="lg">
        <Input
          {...inputStyle}
          value={displayTarget}
          aria-label={placeholder}
          placeholder={placeholder}
          name="queryTargetDisplay"
          onChange={handleInputChange}
        />
        <InputRightElement w="max-content" pr={2}>
          <UserIP setTarget={handleUserIPChange} />
        </InputRightElement>
      </InputGroup>
    );
  }

  return (
    <>
      <input {...register('queryTarget')} hidden readOnly value={queryTarget} />
      {field}
    </>
  );
};
