import * as RS from '@radix-ui/react-slider';
import { cn } from '@/lib/cn';

interface SliderProps {
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  onCommit?: (v: number) => void;
  label: string;
  disabled?: boolean;
  className?: string;
  valueText?: string;
}

export function Slider({ value, min, max, step, onChange, onCommit, label, disabled, className, valueText }: SliderProps) {
  return (
    <RS.Root
      className={cn('relative flex h-5 w-full touch-none select-none items-center', disabled && 'opacity-50', className)}
      value={[value]}
      min={min}
      max={max}
      step={step}
      disabled={disabled}
      onValueChange={(v) => onChange(v[0])}
      onValueCommit={(v) => onCommit?.(v[0])}
    >
      <RS.Track className="relative h-1.5 grow rounded-full bg-border">
        <RS.Range className="absolute h-full rounded-full bg-primary" />
      </RS.Track>
      <RS.Thumb
        aria-label={label}
        aria-valuetext={valueText}
        className="block h-4 w-4 rounded-full border-2 border-primary bg-surface shadow focus-visible:outline-2"
      />
    </RS.Root>
  );
}
