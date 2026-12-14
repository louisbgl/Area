import Check from 'lucide-react-native/icons/check';
import ChevronDown from 'lucide-react-native/icons/chevron-down';
import { useEffect, useId, useRef, useState } from 'react';
import type { CSSProperties, KeyboardEvent, ReactNode } from 'react';

export type MenuOption = {
  value: string;
  label: string;
  icon?: ReactNode;
  hint?: string;
  group?: string;
  disabled?: boolean;
};

type Props = {
  id?: string;
  label: string;
  value: string;
  options: MenuOption[];
  placeholder?: string;
  disabled?: boolean;
  invalid?: boolean;
  errorId?: string;
  fieldLoc?: string;
  compact?: boolean;
  onChange: (value: string) => void;
};

export default function SelectMenu({ id, label, value, options, placeholder, disabled, invalid,
  errorId, fieldLoc, compact, onChange }: Props) {
  const menuId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState<CSSProperties>({});
  const selected = options.find(option => option.value === value);

  useEffect(() => {
    if (!open) return;
    function close(event: Event) {
      if (event.target instanceof Node && menu.current?.contains(event.target)) return;
      menu.current?.hidePopover();
    }
    window.addEventListener('scroll', close, true);
    window.addEventListener('resize', close);
    return () => {
      window.removeEventListener('scroll', close, true);
      window.removeEventListener('resize', close);
    };
  }, [open]);

  function place() {
    const rect = trigger.current?.getBoundingClientRect();
    if (!rect) return;
    const below = window.innerHeight - rect.bottom - 12;
    const above = rect.top - 12;
    const upwards = below < 220 && above > below;
    const width = Math.min(Math.max(rect.width, compact ? 280 : 240), window.innerWidth - 24);
    setPosition({
      left: Math.max(12, Math.min(rect.left, window.innerWidth - width - 12)), width,
      top: upwards ? 'auto' : rect.bottom + 6,
      bottom: upwards ? window.innerHeight - rect.top + 6 : 'auto',
      maxHeight: Math.min(320, upwards ? above : below),
    });
  }

  function choose(option: MenuOption) {
    if (option.disabled) return;
    menu.current?.hidePopover();
    trigger.current?.focus();
    if (option.value !== value) onChange(option.value);
  }

  function navigate(event: KeyboardEvent) {
    if (event.key === 'Tab') { menu.current?.hidePopover(); return; }
    if (event.key === 'Escape') { trigger.current?.focus(); return; }
    const navigation = ['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key);
    if (!navigation && (event.key.length !== 1 || event.key === ' ')) return;
    event.preventDefault();
    if (!open) { place(); menu.current?.showPopover(); }
    const buttons = Array.from(menu.current?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)') ?? []);
    const current = buttons.findIndex(button => button === document.activeElement);
    let next = event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1
      : event.key === 'ArrowUp' ? (current < 0 ? buttons.length - 1 : (current - 1 + buttons.length) % buttons.length)
        : (current + 1) % buttons.length;
    if (!navigation) next = buttons.findIndex(button => button.textContent?.trim().toLocaleLowerCase().startsWith(event.key.toLocaleLowerCase()));
    buttons[next]?.focus();
  }

  return <div className={`builder-menu${compact ? ' builder-menu-compact' : ''}`} onKeyDown={navigate}>
    <button ref={trigger} id={id} type="button" className="builder-menu-trigger" role="combobox"
      aria-label={label} aria-haspopup="listbox" aria-expanded={open} aria-controls={menuId}
      aria-invalid={invalid} aria-describedby={errorId} data-field-loc={fieldLoc}
      disabled={disabled} popoverTarget={menuId} onClick={place}>
      {selected?.icon}<span className={selected ? undefined : 'builder-menu-placeholder'}>{selected?.label ?? placeholder ?? label}</span>
      <ChevronDown size={15} aria-hidden />
    </button>
    <div ref={menu} id={menuId} popover="auto" role="listbox" aria-label={label}
      className="builder-menu-popup" style={position} onToggle={event => setOpen(event.newState === 'open')}>
      {options.map((option, index) => <div key={option.value}>
        {option.group && option.group !== options[index - 1]?.group && <div className="builder-menu-group">{option.group}</div>}
        <button type="button" role="option" aria-selected={value === option.value} disabled={option.disabled}
          className="builder-menu-option" onClick={() => choose(option)}>
          {option.icon}<span className="builder-menu-copy"><span>{option.label}</span>{option.hint && <small>{option.hint}</small>}</span>
          {value === option.value && <Check size={16} aria-hidden />}
        </button>
      </div>)}
    </div>
  </div>;
}
