'use client';

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';

interface ChannelComparisonChartProps {
  data: Array<{
    title: string | null;
    avg_vph: number;
    total_views: number;
    outliers_count: number;
    views_gained_7d: number;
  }>;
  title?: string;
  metric?: 'avg_vph' | 'total_views' | 'outliers_count' | 'views_gained_7d';
}

const METRIC_LABELS = {
  avg_vph: 'VPH Médio',
  total_views: 'Total de Views',
  outliers_count: 'Outliers',
  views_gained_7d: 'Views (7d)',
};

const COLORS = [
  '#22c55e', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6',
  '#ec4899', '#06b6d4', '#84cc16', '#f97316', '#6366f1',
];

/** Format number for axis tick (e.g. 1.0M, 5.0K). Exported for tests. */
export function formatChannelComparisonAxisTick(value: number): string {
  if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toString();
}

/** Format number for tooltip. Exported for tests. */
export function formatChannelComparisonTooltipValue(value: number): string {
  if (value >= 1000000) return `${(value / 1000000).toFixed(2)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}K`;
  return value.toLocaleString();
}

export function ChannelComparisonChart({
  data,
  title = 'Comparativo de Canais',
  metric = 'avg_vph',
}: ChannelComparisonChartProps) {
  // Limita a 10 canais e ordena pela métrica selecionada
  const sortedData = [...data]
    .sort((a, b) => b[metric] - a[metric])
    .slice(0, 10)
    .map(item => ({
      ...item,
      displayTitle: item.title || 'Canal sem título',
    }));

  return (
    <div className="bg-surface border border-border rounded-xl p-4 shadow-sm transition-shadow duration-300 hover:shadow-md">
      <h3 className="text-sm font-semibold text-foreground mb-4">{title}</h3>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={sortedData}
            layout="vertical"
            margin={{ top: 5, right: 30, left: 120, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
              tickFormatter={formatChannelComparisonAxisTick}
            />
            <YAxis
              type="category"
              dataKey="displayTitle"
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
              width={110}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: '8px',
                fontSize: '12px',
              }}
              formatter={(value, _name, props) => {
                const item = props.payload;
                const formatted = formatChannelComparisonTooltipValue(value as number);
                return [
                  `${formatted} ${METRIC_LABELS[metric]}`,
                  item.displayTitle,
                ];
              }}
            />
            <Bar dataKey={metric} radius={[0, 4, 4, 0]}>
              {sortedData.map((_, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
