import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { OutlierFiltersPanel } from '@/components/dashboard/outlier-filters';
import type { OutlierFilters } from '@/lib/api/dashboard';

const mockChannels = [
  { id: '1', title: 'Channel 1' },
  { id: '2', title: 'Channel 2' },
];

describe('OutlierFiltersPanel', () => {
  const defaultProps = {
    channels: mockChannels,
    filters: {
      sort_by: 'last_vph' as const,
      sort_order: 'desc' as const,
      limit: 100,
    } as OutlierFilters,
    onFiltersChange: jest.fn(),
    onApplyFilters: jest.fn(),
    onResetFilters: jest.fn(),
    isLoading: false,
  };

  it('renders filter panel', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    
    expect(screen.getByText('Filtros Avançados')).toBeInTheDocument();
  });

  it('calls onApplyFilters when apply button clicked', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const applyButton = screen.getByText('Aplicar Filtros');
    fireEvent.click(applyButton);
    expect(defaultProps.onApplyFilters).toHaveBeenCalled();
  });

  it('calls onResetFilters when reset button clicked', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const resetButton = screen.getByText('Limpar');
    fireEvent.click(resetButton);
    expect(defaultProps.onResetFilters).toHaveBeenCalled();
  });

  it('disables buttons when loading', () => {
    render(<OutlierFiltersPanel {...defaultProps} isLoading={true} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const applyButton = screen.getByText('Carregando...');
    expect(applyButton).toBeDisabled();
  });

  it('calls onFiltersChange when channel selected', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const channelSelect = screen.getByLabelText('Canal');
    fireEvent.change(channelSelect, { target: { value: '1' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalled();
  });
});
