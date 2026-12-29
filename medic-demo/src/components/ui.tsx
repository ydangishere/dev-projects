import { Button, Skeleton, Table, UnstyledButton } from '@mantine/core';
import {
  IconAlertOctagon, IconAlertTriangle, IconArrowDown, IconArrowUp, IconCheck, IconCircleCheck, IconInfoCircle, IconMinus, IconSelector,
} from '@tabler/icons-react';
import { type ReactNode, useMemo, useState } from 'react';
import type { StatusTone } from '../design/tokens';

const toneIcon = {
  critical: IconAlertOctagon, warning: IconAlertTriangle, success: IconCircleCheck, info: IconInfoCircle, neutral: IconMinus,
};

export const Eyebrow = ({ children }: { children: ReactNode }) => <span className="cc-eyebrow">{children}</span>;

export const CheckList = ({ items }: { items: string[] }) => (
  <ul className="cc-checks">{items.map((t) => <li key={t}><IconCheck stroke={3} aria-hidden /><span>{t}</span></li>)}</ul>
);

export function StatusBadge({ tone, children }: { tone: StatusTone; children: ReactNode }) {
  const Icon = toneIcon[tone];
  return <span className="cc-badge" data-tone={tone}><Icon size={14} stroke={2.2} aria-hidden />{children}</span>;
}

export function ClinicalAlert({ tone, title, children, action }: { tone: StatusTone; title: string; children?: ReactNode; action?: ReactNode }) {
  const Icon = toneIcon[tone];
  return (
    <div className="cc-alert" data-tone={tone} role={tone === 'critical' ? 'alert' : 'status'}>
      <Icon size={20} aria-hidden />
      <div className="cc-alert-body"><strong>{title}</strong>{children && <div>{children}</div>}</div>
      {action}
    </div>
  );
}

export function Panel({ title, meta, children, flush }: { title?: string; meta?: ReactNode; children: ReactNode; flush?: boolean }) {
  return (
    <section className="cc-panel" data-flush={flush || undefined}>
      {title && <header className="cc-panel-head"><h3>{title}</h3>{meta}</header>}
      {children}
    </section>
  );
}

export function Metric({ label, value, unit, when, tone, note }: { label: string; value: string; unit?: string; when: string; tone?: StatusTone; note?: string }) {
  return (
    <div className="cc-metric">
      <span className="cc-label">{label}</span>
      <span className="cc-metric-value">{value}{unit && <small>{unit}</small>}</span>
      {tone && note && <StatusBadge tone={tone}>{note}</StatusBadge>}
      <span className="cc-caption">{when}</span>
    </div>
  );
}

export interface Column<T> { key: string; header: string; cell: (row: T) => ReactNode; sort?: (row: T) => string | number; numeric?: boolean }

export function DataTable<T>({ caption, columns, rows, rowKey }: { caption: string; columns: Column<T>[]; rows: T[]; rowKey: (r: T) => string }) {
  const [order, setOrder] = useState<{ key: string; dir: 1 | -1 } | null>(null);
  const sorted = useMemo(() => {
    const by = columns.find((c) => c.key === order?.key)?.sort;
    if (!by || !order) return rows;
    return [...rows].sort((a, b) => (by(a) < by(b) ? -1 : by(a) > by(b) ? 1 : 0) * order.dir);
  }, [rows, columns, order]);
  return (
    <div className="cc-table-wrap" tabIndex={0} role="region" aria-label={caption}>
      <Table className="cc-table">
        <Table.Caption className="cc-sr">{caption}</Table.Caption>
        <Table.Thead>
          <Table.Tr>
            {columns.map((c) => {
              const dir = order?.key === c.key ? order.dir : 0;
              const Icon = dir === 1 ? IconArrowUp : dir === -1 ? IconArrowDown : IconSelector;
              return (
                <Table.Th key={c.key} data-numeric={c.numeric || undefined} aria-sort={dir === 1 ? 'ascending' : dir === -1 ? 'descending' : undefined}>
                  {c.sort ? (
                    <UnstyledButton className="cc-sort" onClick={() => setOrder({ key: c.key, dir: dir === 1 ? -1 : 1 })}>
                      {c.header}<Icon size={14} aria-hidden />
                    </UnstyledButton>
                  ) : c.header}
                </Table.Th>
              );
            })}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {sorted.map((r) => (
            <Table.Tr key={rowKey(r)}>{columns.map((c) => <Table.Td key={c.key} data-numeric={c.numeric || undefined}>{c.cell(r)}</Table.Td>)}</Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </div>
  );
}

export function LoadingState({ label }: { label: string }) {
  return (
    <div role="status" className="cc-loading">
      <span className="cc-sr">{label}</span>
      <Skeleton height={16} width="45%" /><Skeleton height={14} /><Skeleton height={14} width="80%" />
    </div>
  );
}

export function StateMessage({ tone, title, children, action, onAction }: { tone: StatusTone; title: string; children: ReactNode; action?: string; onAction?: () => void }) {
  const Icon = toneIcon[tone];
  return (
    <div className="cc-state" data-tone={tone} role={tone === 'critical' ? 'alert' : 'status'}>
      <Icon size={24} aria-hidden />
      <strong>{title}</strong>
      <p>{children}</p>
      {action && <Button variant="default" size="sm" onClick={onAction}>{action}</Button>}
    </div>
  );
}
