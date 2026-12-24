import type { CSSProperties, ReactNode } from 'react'
import { CheckIcon, ClockIcon, CrossIcon, DashIcon, InfoIcon, SearchIcon, WarningIcon } from './icons'

export type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

const TONE_ICONS: Record<Tone, () => ReactNode> = {
  success: CheckIcon,
  warning: ClockIcon,
  danger: CrossIcon,
  info: InfoIcon,
  neutral: DashIcon,
}

/** Status label. Always icon + text, never color alone. */
export const StatusBadge = ({ tone, children }: { tone: Tone, children: ReactNode }) => {
  const ToneIcon = TONE_ICONS[tone]
  return <span className={`ds-badge ds-tone-${tone}`}><ToneIcon />{children}</span>
}

interface AlertProps {
  tone: Tone
  title?: ReactNode
  children?: ReactNode
  action?: ReactNode
}

export const Alert = ({ tone, title, children, action }: AlertProps) => (
  <div className={`ds-alert ds-tone-${tone}`} role={tone === 'danger' ? 'alert' : 'status'}>
    {tone === 'warning' ? <WarningIcon /> : TONE_ICONS[tone]()}
    <div>
      {title && <div className="ds-alert__title">{title}</div>}
      {children && <div className="ds-alert__body">{children}</div>}
      {action && <div className="ds-alert__action">{action}</div>}
    </div>
  </div>
)

interface StateProps {
  title: ReactNode
  text?: ReactNode
  action?: ReactNode
}

export const EmptyState = ({ title, text, action }: StateProps) => (
  <div className="ds-state" role="status">
    <SearchIcon />
    <p className="ds-state__title">{title}</p>
    {text && <p className="ds-state__text">{text}</p>}
    {action && <div className="ds-state__action">{action}</div>}
  </div>
)

export const ErrorState = ({ title, text, action }: StateProps) => (
  <div className="ds-state ds-state--error" role="alert">
    <WarningIcon />
    <p className="ds-state__title">{title}</p>
    {text && <p className="ds-state__text">{text}</p>}
    {action && <div className="ds-state__action">{action}</div>}
  </div>
)

export const Skeleton = ({ height = 16, width, style }: { height?: number | string, width?: number | string, style?: CSSProperties }) => (
  <span className="ds-skeleton" style={{ height, width, ...style }} aria-hidden="true" />
)

interface PageHeaderProps {
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
}

export const PageHeader = ({ title, description, actions }: PageHeaderProps) => (
  <header className="ds-page-header">
    <div>
      <h1>{title}</h1>
      {description && <p>{description}</p>}
    </div>
    {actions && <div className="ds-page-header__actions">{actions}</div>}
  </header>
)

interface CardProps {
  title?: ReactNode
  className?: string
  children: ReactNode
}

export const Card = ({ title, className, children }: CardProps) => (
  <section className={`ds-card${className ? ` ${className}` : ''}`}>
    {title && <h2 className="ds-card__title">{title}</h2>}
    {children}
  </section>
)

interface KpiCardProps {
  label: ReactNode
  /** What the number counts. Required: a KPI without a definition is not readable. */
  hint: ReactNode
  value?: ReactNode
  loading?: boolean
}

export const KpiCard = ({ label, hint, value, loading }: KpiCardProps) => (
  <div className="ds-kpi" aria-busy={loading || undefined}>
    <span className="ds-kpi__label">{label}</span>
    <span className="ds-kpi__value">{loading ? <Skeleton height={34} width="60%" /> : value}</span>
    <span className="ds-kpi__hint">{hint}</span>
  </div>
)

export interface PriceLine {
  label: ReactNode
  value: ReactNode
}

interface PriceBreakdownProps {
  lines: PriceLine[]
  total: PriceLine
  note?: ReactNode
}

export const PriceBreakdown = ({ lines, total, note }: PriceBreakdownProps) => (
  <div>
    <dl className="ds-price">
      {lines.map((line, index) => (
        <div className="ds-price__row" key={index}>
          <dt>{line.label}</dt>
          <dd>{line.value}</dd>
        </div>
      ))}
      <div className="ds-price__row ds-price__row--total">
        <dt>{total.label}</dt>
        <dd>{total.value}</dd>
      </div>
    </dl>
    {note && <p className="ds-price__note">{note}</p>}
  </div>
)

export const DetailList = ({ items }: { items: PriceLine[] }) => (
  <dl className="ds-details">
    {items.map((item, index) => (
      <div key={index}>
        <dt>{item.label}</dt>
        <dd>{item.value}</dd>
      </div>
    ))}
  </dl>
)

/** Progress through an ordered flow. The steps are data: flows can change without touching the component. */
export const Stepper = ({ steps, current, label }: { steps: string[], current: number, label: string }) => (
  <ol className="ds-stepper" aria-label={label}>
    {steps.map((step, index) => {
      const state = index < current ? 'done' : index === current ? 'current' : 'upcoming'
      return (
        <li key={step} data-state={state} aria-current={state === 'current' ? 'step' : undefined}>
          {`${index + 1}. ${step}`}
        </li>
      )
    })}
  </ol>
)

export interface TimelineItem {
  title: ReactNode
  text?: ReactNode
  state: 'done' | 'current' | 'upcoming' | 'failed'
}

export const Timeline = ({ items }: { items: TimelineItem[] }) => (
  <ol className="ds-timeline">
    {items.map((item, index) => (
      <li key={index} data-state={item.state} aria-current={item.state === 'current' ? 'step' : undefined}>
        <div className="ds-timeline__title">{item.title}</div>
        {item.text && <div className="ds-timeline__text">{item.text}</div>}
      </li>
    ))}
  </ol>
)

/** Brand lockup: the "X" of two crossing roads, plus the site name. The mark alone is decorative. */
export const BrandLogo = ({ name }: { name: string }) => (
  <span className="ds-logo">
    <svg viewBox="0 0 32 32" aria-hidden="true">
      <rect className="ds-logo__tile" width="32" height="32" rx="8" />
      <path className="ds-logo__road" d="M9.5 8.5 22.5 23.5" />
      <path className="ds-logo__route" d="M22.5 8.5 9.5 23.5" />
      <path className="ds-logo__lane" d="M22.5 8.5 9.5 23.5" />
    </svg>
    {name}
  </span>
)
