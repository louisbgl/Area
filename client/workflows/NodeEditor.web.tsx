import { useTranslation } from 'react-i18next';
import type { components } from '../api/schema';
import type { BuilderFieldError, Catalogue, Variable } from './model';
import ParameterInput, { FieldError } from './ParameterInput.web';
import { parameterDefaults, parameterFields } from './parameters';
import SelectMenu from './SelectMenu.web';
import ServiceLogo from './ServiceLogo.web';

type Node = components['schemas']['Trigger'];
type Props = {
  node: Node;
  kind: 'actions' | 'reactions';
  loc: string;
  catalogue: Catalogue;
  connected: string[];
  variables: Variable[];
  errors: BuilderFieldError[];
  onChange: (node: Node) => void;
};

export default function NodeEditor({ node, kind, loc, catalogue, connected, variables, errors, onChange }: Props) {
  const { t } = useTranslation();
  const services = catalogue.services.filter(service => service[kind].length > 0);
  const service = services.find(service => service[kind].some(definition => definition.id === node.type));
  const definition = service?.[kind].find(definition => definition.id === node.type);
  const invalid = errors.some(error => error.loc === `${loc}.type`);

  function select(type: string) {
    const selected = services.flatMap(service => service[kind]).find(node => node.id === type);
    onChange({ type, params: selected ? parameterDefaults(selected) : {} });
  }

  return <>
    <div className="builder-selects">
      <div className="builder-field"><label htmlFor={`${loc}-service`}>{t('builder.service')}</label>
        <SelectMenu id={`${loc}-service`} label={t('builder.service')} value={service?.id ?? ''}
          placeholder={t('builder.service')} fieldLoc={`${loc}.type`} invalid={invalid}
          errorId={invalid ? `error-${loc}.type` : undefined}
          options={services.map(service => ({ value: service.id, label: service.name,
            icon: <ServiceLogo service={service.id} />,
            disabled: service.auth !== 'none' && !connected.includes(service.id),
            hint: service.auth !== 'none' && !connected.includes(service.id) ? t('builder.connectionRequired') : undefined,
          }))}
          onChange={id => select(services.find(service => service.id === id)?.[kind][0]?.id ?? '')} />
      </div>
      <div className="builder-field"><label htmlFor={`${loc}-type`}>{t(kind === 'actions' ? 'builder.event' : 'builder.action')}</label>
        <SelectMenu id={`${loc}-type`} label={t(kind === 'actions' ? 'builder.event' : 'builder.action')}
          value={node.type} disabled={!service} invalid={invalid}
          options={[
            ...(!definition && node.type ? [{ value: node.type, label: t('builder.unavailableNode', { type: node.type }) }] : []),
            ...(service?.[kind] ?? []).map(node => ({ value: node.id,
              label: t(`builder.nodes.${node.id}`, { defaultValue: node.name }),
            })),
          ]} onChange={select} />
      </div>
    </div>
    <FieldError loc={`${loc}.type`} errors={errors} />
    {services.length === 0 && <p className="builder-muted" role="status">{t(kind === 'actions' ? 'builder.noTriggers' : 'builder.noReactions')}</p>}
    {service?.auth === 'oauth2' && !connected.includes(service.id) && <p className="builder-field-error">{t('builder.connectFirst', { service: service.name })}</p>}
    {definition && <div className="builder-params">{parameterFields(definition).map(field => <ParameterInput key={`${node.type}.${field.name}`}
      field={{ ...field, label: t(`builder.parameters.${field.name}`, { defaultValue: field.label }) }} loc={`${loc}.params.${field.name}`} value={node.params[field.name]}
      variables={variables} errors={errors} onChange={value => {
        const params = { ...node.params };
        if (value === undefined) delete params[field.name];
        else params[field.name] = value;
        onChange({ ...node, params });
      }} />)}</div>}
  </>;
}
