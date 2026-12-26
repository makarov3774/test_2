import { Field } from '../../../components/ui/Field';
import { Input } from '../../../components/ui/Input';
import { Select } from '../../../components/ui/Select';
import { GUESTS_OPTIONS } from '../../../lib/constants';
import { addDaysISO, todayISO } from '../../../lib/format';
import { cn } from '../../../lib/utils';
import { isValidISODate, minCheckoutFor } from '../stay';

export interface StayDatesPanelProps {
  checkIn: string;
  checkOut: string;
  guests: number;
  onChange: (next: { checkIn: string; checkOut: string; guests: number }) => void;
  className?: string;
  idPrefix?: string;
}

export function StayDatesPanel({
  checkIn,
  checkOut,
  guests,
  onChange,
  className,
  idPrefix = 'stay',
}: StayDatesPanelProps) {
  const handleCheckIn = (value: string) => {
    if (!isValidISODate(value)) {
      return;
    }
    const nextCheckOut =
      isValidISODate(checkOut) && checkOut > value ? checkOut : addDaysISO(value, 1);
    onChange({ checkIn: value, checkOut: nextCheckOut, guests });
  };

  const handleCheckOut = (value: string) => {
    if (!isValidISODate(value)) {
      return;
    }
    const nextCheckOut = value <= checkIn ? addDaysISO(checkIn, 1) : value;
    onChange({ checkIn, checkOut: nextCheckOut, guests });
  };

  return (
    <div className={cn('stay-dates', className)}>
      <Field label="Заезд" htmlFor={`${idPrefix}-check-in`}>
        <Input
          id={`${idPrefix}-check-in`}
          type="date"
          value={checkIn}
          min={todayISO()}
          onChange={(event) => handleCheckIn(event.target.value)}
        />
      </Field>
      <Field label="Выезд" htmlFor={`${idPrefix}-check-out`}>
        <Input
          id={`${idPrefix}-check-out`}
          type="date"
          value={checkOut}
          min={minCheckoutFor(checkIn)}
          onChange={(event) => handleCheckOut(event.target.value)}
        />
      </Field>
      <Field label="Гости" htmlFor={`${idPrefix}-guests`}>
        <Select
          id={`${idPrefix}-guests`}
          value={guests}
          onChange={(event) => onChange({ checkIn, checkOut, guests: Number(event.target.value) })}
        >
          {GUESTS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </Field>
    </div>
  );
}
