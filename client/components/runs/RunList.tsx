import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import type { components } from '../../api/schema';
import FormProblem from '../form/FormProblem';
import MutedText from '../layout/MutedText';
import Button from '../ui/Button';
import RunRow from './RunRow';

type Props = {
  page: components['schemas']['RunPage'];
  onLoadMore: () => void;
  moreBusy: boolean;
  moreError: string | null;
};

/** A workflow's runs, and **Load more** while the server has older ones. */
export default function RunList({ page, onLoadMore, moreBusy, moreError }: Props) {
  const { t } = useTranslation();
  if (page.items.length === 0) return <MutedText>{t('runs.empty')}</MutedText>;
  return (
    <View>
      {page.items.map((run) => <RunRow key={run.id} run={run} />)}
      <FormProblem code={moreError} />
      {page.next_cursor && (
        <Button variant="ghost" onPress={onLoadMore} busy={moreBusy}>{t('runs.loadMore')}</Button>
      )}
    </View>
  );
}
