import './ServiceLogo.css';

// Services with an icon in public/services/<id>.svg; the others show their initial
const WITH_ICON = new Set(['github', 'ntfy', 'youtube']);

export default function ServiceLogo({ service }: { service: string }) {
  return <span className={`builder-service-logo builder-service-${service}`} aria-hidden>
    {WITH_ICON.has(service)
      ? <img src={`/services/${service}.svg`} alt="" />
      : service.slice(0, 1).toUpperCase()}
  </span>;
}
