import { render, screen } from '@testing-library/react';
import { VphDistributionChart } from '@/components/dashboard/charts/vph-distribution-chart';

describe('VphDistributionChart', () => {
  const mockData = [
    { range: '0-1K', count: 50, percentage: 50 },
    { range: '1K-5K', count: 30, percentage: 30 },
    { range: '5K-10K', count: 15, percentage: 15 },
    { range: '10K+', count: 5, percentage: 5 },
  ];

  it('renders with data', () => {
    render(<VphDistributionChart data={mockData} />);
    
    expect(screen.getByText('Distribuição por VPH')).toBeInTheDocument();
  });

  it('renders with custom title', () => {
    render(<VphDistributionChart data={mockData} title="VPH por Faixa" />);
    
    expect(screen.getByText('VPH por Faixa')).toBeInTheDocument();
  });

  it('renders empty state when no data', () => {
    render(<VphDistributionChart data={[]} />);
    
    expect(screen.getByText('Distribuição por VPH')).toBeInTheDocument();
  });
});
