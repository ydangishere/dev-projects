import { SegmentedControl, Table } from '@mantine/core';
import { useState } from 'react';
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { color, font, series } from '../design/tokens';

export interface TrendSeries { key: string; label: string; target?: number }
export type TrendPoint = { date: string } & Record<string, string | number>;

/** Up to three measures that share one unit. Always offers the same numbers as a table. */
export function TrendChart({ title, unit, data, lines, domain }: { title: string; unit: string; data: TrendPoint[]; lines: TrendSeries[]; domain: [number, number] }) {
  const [view, setView] = useState('chart');
  const shown = lines.slice(0, series.length);
  const tick = { fill: color.textMuted, fontSize: 12, fontFamily: font.data };
  return (
    <figure className="cc-chart">
      <figcaption>
        <div><h3>{title}</h3><span className="cc-caption">{unit}</span></div>
        <SegmentedControl size="xs" value={view} onChange={setView} data={[{ value: 'chart', label: 'Chart' }, { value: 'table', label: 'Table' }]} aria-label={`${title} view`} />
      </figcaption>
      {view === 'chart' ? (
        <>
          {shown.length > 1 && (
            <ul className="cc-legend">{shown.map((s, i) => <li key={s.key}><i style={{ background: series[i] }} />{s.label}</li>)}</ul>
          )}
          <div className="cc-chart-plot" role="img" aria-label={`${title}, ${data[0]?.date} to ${data.at(-1)?.date}. ${shown.map((s) => `${s.label} latest ${data.at(-1)?.[s.key]} ${unit}`).join('. ')}`}>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={data} margin={{ top: 12, right: 44, bottom: 0, left: -12 }} accessibilityLayer={false}>
                <CartesianGrid vertical={false} stroke={color.surfaceSunken} />
                <XAxis dataKey="date" tick={tick} tickLine={false} axisLine={{ stroke: color.line }} padding={{ left: 12, right: 8 }} />
                <YAxis domain={domain} tick={tick} tickLine={false} axisLine={false} tickCount={5} />
                {shown.filter((s) => s.target !== undefined).map((s) => (
                  <ReferenceLine key={s.key} y={s.target} stroke={color.textMuted} strokeWidth={1.5} strokeDasharray="6 4"
                    label={{ value: `${s.label} target ${s.target}`, position: Number(data[0]?.[s.key]) <= s.target! ? 'insideBottomLeft' : 'insideTopLeft', fill: color.textMuted, fontSize: 12, fontFamily: font.data }} />
                ))}
                <Tooltip isAnimationActive={false} cursor={{ stroke: color.lineControl }} contentStyle={{ borderRadius: 10, borderColor: color.line, fontSize: 13, color: color.text }} itemStyle={{ color: color.text }} formatter={(v) => `${v} ${unit}`} />
                {shown.map((s, i) => (
                  <Line key={s.key} dataKey={s.key} name={s.label} type="linear" stroke={series[i]} strokeWidth={2} isAnimationActive={false}
                    dot={{ r: 4, fill: series[i], stroke: color.surface, strokeWidth: 2 }} activeDot={{ r: 6 }}
                    label={(p: { x?: number | string; y?: number | string; index?: number; value?: unknown }) =>
                      p.index === data.length - 1
                        ? <text x={Number(p.x) + 10} y={Number(p.y) + 4} fill={color.text} fontSize={13} fontWeight={600} fontFamily={font.data}>{String(p.value)}</text>
                        : <g />} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : (
        <Table className="cc-table">
          <Table.Thead><Table.Tr><Table.Th>Date</Table.Th>{shown.map((s) => <Table.Th key={s.key} data-numeric>{s.label}{s.target !== undefined && ` (target ${s.target})`}</Table.Th>)}</Table.Tr></Table.Thead>
          <Table.Tbody>{data.map((d) => <Table.Tr key={d.date}><Table.Td>{d.date}</Table.Td>{shown.map((s) => <Table.Td key={s.key} data-numeric>{d[s.key]}</Table.Td>)}</Table.Tr>)}</Table.Tbody>
        </Table>
      )}
    </figure>
  );
}
