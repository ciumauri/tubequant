import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import {
  GrowthTimelineChart,
  formatGrowthTimelineAxisTick,
  formatGrowthTimelineTooltipValue,
} from '@/components/dashboard/charts/growth-timeline-chart';

const mockData = [
  { date: '2024-01-01', total_views: 10000, total_subscribers: 500 },
  { date: '2024-01-02', total_views: 15000, total_subscribers: 520 },
];

describe('GrowthTimelineChart', () => {
  it('renders with default title', () => {
    render(<GrowthTimelineChart data={mockData} />);
    expect(screen.getByText('Crescimento ao Longo do Tempo')).toBeInTheDocument();
  });

  it('renders with custom title', () => {
    render(<GrowthTimelineChart data={mockData} title="Evolução do Canal" />);
    expect(screen.getByText('Evolução do Canal')).toBeInTheDocument();
  });

  it('renders with empty data', () => {
    render(<GrowthTimelineChart data={[]} />);
    expect(screen.getByText('Crescimento ao Longo do Tempo')).toBeInTheDocument();
  });
});

describe('formatGrowthTimelineAxisTick', () => {
  it('formats millions with one decimal', () => {
    expect(formatGrowthTimelineAxisTick(1000000)).toBe('1.0M');
    expect(formatGrowthTimelineAxisTick(2500000)).toBe('2.5M');
  });
  it('formats thousands with one decimal', () => {
    expect(formatGrowthTimelineAxisTick(1000)).toBe('1.0K');
    expect(formatGrowthTimelineAxisTick(5500)).toBe('5.5K');
  });
  it('returns raw number for values below 1000', () => {
    expect(formatGrowthTimelineAxisTick(100)).toBe('100');
  });
});

describe('formatGrowthTimelineTooltipValue', () => {
  it('formats millions with two decimals', () => {
    expect(formatGrowthTimelineTooltipValue(1000000)).toBe('1.00M');
    expect(formatGrowthTimelineTooltipValue(1234567)).toBe('1.23M');
  });
  it('formats thousands with one decimal', () => {
    expect(formatGrowthTimelineTooltipValue(1000)).toBe('1.0K');
  });
  it('returns string for values below 1000', () => {
    expect(formatGrowthTimelineTooltipValue(100)).toBe('100');
  });
});
