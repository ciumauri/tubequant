'use client';

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';

interface GrowthTimelineChartProps {
  data: Array<{
    date: string;
    total_views: number;
    total_subscribers: number;
  }>;
  title?: string;
}

/** Format number for axis tick (e.g. 1.0M, 5.0K). Exported for tests. */
export function formatGrowthTimelineAxisTick(value: number): string {
  if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toString();
}

/** Format number for tooltip (M with 2 decimals). Exported for tests. */
export function formatGrowthTimelineTooltipValue(value: number): string {
  if (value >= 1000000) return `${(value / 1000000).toFixed(2)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toString();
}

export function GrowthTimelineChart({ data, title = 'Crescimento ao Longo do Tempo' }: GrowthTimelineChartProps) {
  // Formata as datas para exibição
  const formattedData = data.map(item => ({
    ...item,
    dateFormatted: new Date(item.date).toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' }),
  }));

  return (
    <div className="bg-surface border border-border rounded-xl p-4 shadow-sm transition-shadow duration-300 hover:shadow-md">
      <h3 className="text-sm font-semibold text-foreground mb-4">{title}</h3>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={formattedData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="colorViews" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="colorSubs" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#22c55e" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis
              dataKey="dateFormatted"
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
            />
            <YAxis
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
              tickFormatter={formatGrowthTimelineAxisTick}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: '8px',
                fontSize: '12px',
              }}
              formatter={(value, name) => {
                const formatted = formatGrowthTimelineTooltipValue(value as number);
                return [formatted, name === 'total_views' ? 'Total de Views' : 'Inscritos'];
              }}
            />
            <Area
              type="monotone"
              dataKey="total_views"
              stroke="#3b82f6"
              fillOpacity={1}
              fill="url(#colorViews)"
              strokeWidth={2}
              name="total_views"
            />
            <Area
              type="monotone"
              dataKey="total_subscribers"
              stroke="#22c55e"
              fillOpacity={1}
              fill="url(#colorSubs)"
              strokeWidth={2}
              name="total_subscribers"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
