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
    
    const applyButton = screen.getByText('Aplicar');
    fireEvent.click(applyButton);
    
    expect(defaultProps.onApplyFilters).toHaveBeenCalled();
  });

  it('calls onResetFilters when reset button clicked', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    
    const resetButton = screen.getByText('Resetar');
    fireEvent.click(resetButton);
    
    expect(defaultProps.onResetFilters).toHaveBeenCalled();
  });

  it('disables buttons when loading', () => {
    render(<OutlierFiltersPanel {...defaultProps} isLoading={true} />);
    
    const applyButton = screen.getByText('Aplicar');
    expect(applyButton).toBeDisabled();
  });

  it('calls onFiltersChange when channel selected', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    
    const channelSelect = screen.getByLabelText('Canal');
    fireEvent.change(channelSelect, { target: { value: '1' } });
    
    expect(defaultProps.onFiltersChange).toHaveBeenCalled();
  });
});
