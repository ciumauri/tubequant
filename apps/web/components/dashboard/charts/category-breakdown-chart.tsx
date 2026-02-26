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
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';

interface CategoryBreakdownChartProps {
  data: Array<{
    category: string;
    avg_vph: number;
    total_channels: number;
    total_videos: number;
  }>;
  title?: string;
}

const COLORS = [
  '#22c55e', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6',
  '#ec4899', '#06b6d4', '#84cc16', '#f97316', '#6366f1',
];

export function CategoryBreakdownChart({
  data,
  title,
}: CategoryBreakdownChartProps) {
  useLocale();
  const displayTitle = title ?? t('pages.insights.performanceByNiche', 'Performance por Nicho');
  // Ordena por VPH médio decrescente
  const sortedData = [...data].sort((a, b) => b.avg_vph - a.avg_vph).slice(0, 10);

  return (
    <div className="bg-surface border border-border rounded-xl p-4 shadow-sm transition-shadow duration-300 hover:shadow-md">
      <h3 className="text-sm font-semibold text-foreground mb-4">{displayTitle}</h3>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={sortedData}
            layout="vertical"
            margin={{ top: 5, right: 30, left: 100, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
            />
            <YAxis
              type="category"
              dataKey="category"
              tick={{ fill: 'var(--foreground-subtle)', fontSize: 11 }}
              width={90}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: '8px',
                fontSize: '12px',
              }}
              formatter={(value, name, props) => {
                const item = props.payload;
                const avgLabel = t('pages.insights.tooltipAvgVph', 'VPH Médio');
                const channelsLabel = t('pages.insights.tooltipChannels', 'Canais');
                const videosLabel = t('pages.insights.videosWord', 'vídeos');
                return [
                  `${avgLabel}: ${Math.round(item.avg_vph).toLocaleString()}\n${channelsLabel}: ${item.total_channels}\n${videosLabel}: ${item.total_videos}`,
                  item.category,
                ];
              }}
            />
            <Bar dataKey="avg_vph" radius={[0, 4, 4, 0]}>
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
