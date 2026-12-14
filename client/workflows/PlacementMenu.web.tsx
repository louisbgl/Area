import CircleCheck from 'lucide-react-native/icons/circle-check';
import CircleX from 'lucide-react-native/icons/circle-x';
import Infinity from 'lucide-react-native/icons/infinity';
import { useTranslation } from 'react-i18next';
import type { Placement } from './model';
import SelectMenu from './SelectMenu.web';

type Props = { placement: Placement; reaction: number; onMove: (to: Placement) => void };

/** Where a reaction runs: always, or in one branch of the condition. Moving keeps it as it is. */
export default function PlacementMenu({ placement, reaction, onMove }: Props) {
  const { t } = useTranslation();
  const icons = { steps: Infinity, then: CircleCheck, else: CircleX };
  return <div className="builder-placement">
    <SelectMenu compact label={t('builder.placement.label', { number: reaction })} value={placement}
      options={(['steps', 'then', 'else'] as const).map(value => {
        const Icon = icons[value];
        return { value, label: t(`builder.placement.${value}`), hint: t(`builder.placement.${value}Hint`),
          icon: <Icon size={15} aria-hidden /> };
      })}
      onChange={to => onMove(to as Placement)} />
  </div>;
}
