import { render, screen } from '@testing-library/react';
import { CategoryBreakdownChart } from '@/components/dashboard/charts/category-breakdown-chart';

describe('CategoryBreakdownChart', () => {
  const mockData = [
    { category: 'Tecnologia', avg_vph: 5000, total_channels: 5, total_videos: 100 },
    { category: 'Educação', avg_vph: 3000, total_channels: 3, total_videos: 50 },
    { category: 'Gaming', avg_vph: 8000, total_channels: 4, total_videos: 80 },
  ];

  it('renders with data', () => {
    render(<CategoryBreakdownChart data={mockData} />);
    
    expect(screen.getByText('Performance por Categoria')).toBeInTheDocument();
  });

  it('renders with custom title', () => {
    render(<CategoryBreakdownChart data={mockData} title="Categorias Populares" />);
    
    expect(screen.getByText('Categorias Populares')).toBeInTheDocument();
  });

  it('renders empty state when no data', () => {
    render(<CategoryBreakdownChart data={[]} />);
    
    expect(screen.getByText('Performance por Categoria')).toBeInTheDocument();
  });
});
