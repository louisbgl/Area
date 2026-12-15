import './ServiceLogo.css';

export default function ServiceLogo({ service }: { service: string }) {
  return <span className={`builder-service-logo builder-service-${service}`} aria-hidden>
    {service === 'github' || service === 'ntfy'
      ? <img src={`/services/${service}.svg`} alt="" />
      : service.slice(0, 1).toUpperCase()}
  </span>;
}
