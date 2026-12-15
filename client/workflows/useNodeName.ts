import { useTranslation } from 'react-i18next';

/** `ntfy.send` to "Send notification", with the builder's translations. Unknown types stay raw. */
export function useNodeName() {
  const { t } = useTranslation();
  return (type: string) => t(`builder.nodes.${type}`, { defaultValue: type });
}
