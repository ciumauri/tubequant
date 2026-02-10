import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import {
  Skeleton,
  StatCardSkeleton,
  ChartSkeleton,
  CardSkeleton,
  InsightsDashboardSkeleton,
} from '@/components/dashboard/skeletons';

describe('Skeletons', () => {
  it('Skeleton renders with default and custom class', () => {
    const { container } = render(<Skeleton className="h-8 w-full" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toBeInTheDocument();
    expect(el).toHaveClass('animate-pulse', 'rounded-md', 'bg-muted', 'h-8', 'w-full');
  });

  it('StatCardSkeleton renders structure', () => {
    const { container } = render(<StatCardSkeleton />);
    expect(container.querySelector('.rounded-xl.border')).toBeInTheDocument();
    expect(container.querySelectorAll('.animate-pulse').length).toBeGreaterThanOrEqual(3);
  });

  it('ChartSkeleton renders title and chart area', () => {
    const { container } = render(<ChartSkeleton />);
    expect(container.querySelector('.bg-surface.border')).toBeInTheDocument();
    expect(container.querySelectorAll('.animate-pulse').length).toBeGreaterThanOrEqual(2);
  });

  it('CardSkeleton renders with default rows', () => {
    const { container } = render(<CardSkeleton />);
    expect(container.querySelector('.rounded-xl.border')).toBeInTheDocument();
    expect(container.querySelectorAll('.flex.items-center.justify-between').length).toBe(3);
  });

  it('CardSkeleton respects rows prop', () => {
    const { container } = render(<CardSkeleton rows={5} />);
    expect(container.querySelectorAll('.flex.items-center.justify-between').length).toBe(5);
  });

  it('InsightsDashboardSkeleton renders full layout', () => {
    const { container } = render(<InsightsDashboardSkeleton />);
    expect(container.querySelector('.flex.flex-col.gap-6')).toBeInTheDocument();
    expect(container.querySelectorAll('.animate-pulse').length).toBeGreaterThan(5);
  });
});
