import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { ChannelComparisonChart } from '@/components/dashboard/charts/channel-comparison-chart';

const mockData = [
  { title: 'Canal A', avg_vph: 5000, total_views: 1000000, outliers_count: 10, views_gained_7d: 5000 },
  { title: 'Canal B', avg_vph: 3000, total_views: 500000, outliers_count: 5, views_gained_7d: 3000 },
  { title: null, avg_vph: 1000, total_views: 100000, outliers_count: 2, views_gained_7d: 500 },
];

describe('ChannelComparisonChart', () => {
  it('renders with default title and metric', () => {
    const { container } = render(<ChannelComparisonChart data={mockData} />);

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
    expect(container.querySelector('.bg-surface.border')).toBeInTheDocument();
  });

  it('renders with custom title', () => {
    render(<ChannelComparisonChart data={mockData} title="Top Canais por VPH" />);

    expect(screen.getByText('Top Canais por VPH')).toBeInTheDocument();
  });

  it('renders with metric total_views', () => {
    render(
      <ChannelComparisonChart data={mockData} metric="total_views" />
    );

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
  });

  it('renders with metric outliers_count', () => {
    render(<ChannelComparisonChart data={mockData} metric="outliers_count" />);

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
  });

  it('renders with metric views_gained_7d', () => {
    render(<ChannelComparisonChart data={mockData} metric="views_gained_7d" />);

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
  });

  it('renders with many channels (sorts and limits to 10 internally)', () => {
    const manyChannels = Array.from({ length: 15 }, (_, i) => ({
      title: `Canal ${i}`,
      avg_vph: 1000 + i * 100,
      total_views: 100000,
      outliers_count: 1,
      views_gained_7d: 100,
    }));

    render(<ChannelComparisonChart data={manyChannels} />);

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
  });

  it('renders with empty data', () => {
    const { container } = render(<ChannelComparisonChart data={[]} />);

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
    expect(container.querySelector('.bg-surface')).toBeInTheDocument();
  });

  it('renders with null title in data (displayTitle fallback)', () => {
    render(
      <ChannelComparisonChart data={[{ title: null, avg_vph: 100, total_views: 0, outliers_count: 0, views_gained_7d: 0 }]} />
    );

    expect(screen.getByText('Comparativo de Canais')).toBeInTheDocument();
  });
});
