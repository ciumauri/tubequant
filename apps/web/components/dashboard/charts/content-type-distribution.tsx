'use client';

import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';

interface ContentTypeDistributionProps {
  shorts: number;
  longs: number;
  title?: string;
}

const COLORS = ['#f59e0b', '#3b82f6']; // warning, info

export function ContentTypeDistribution({
  shorts,
  longs,
  title,
}: ContentTypeDistributionProps) {
  useLocale();
  const displayTitle = title ?? t('pages.insights.distributionByType', 'Distribuição por Tipo');
  const shortsLabel = t('pages.insights.shorts', 'Shorts');
  const longsLabel = t('pages.insights.longVideos', 'Vídeos Longos');
  const data = [
    { name: shortsLabel, value: shorts, color: COLORS[0] },
    { name: longsLabel, value: longs, color: COLORS[1] },
  ];

  const total = shorts + longs;

  return (
    <div className="bg-surface border border-border rounded-xl p-4 shadow-sm transition-shadow duration-300 hover:shadow-md">
      <h3 className="text-sm font-semibold text-foreground mb-4">{displayTitle}</h3>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              cx="50%"
              cy="50%"
              innerRadius={60}
              outerRadius={80}
              paddingAngle={5}
              dataKey="value"
            >
              {data.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: '8px',
                fontSize: '12px',
              }}
              formatter={(value, name) => {
                const percentage = total > 0 ? ((value as number) / total * 100).toFixed(1) : '0';
                return [`${value} (${percentage}%)`, name];
              }}
            />
            <Legend
              verticalAlign="bottom"
              height={36}
              iconType="circle"
              wrapperStyle={{ fontSize: '12px' }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
