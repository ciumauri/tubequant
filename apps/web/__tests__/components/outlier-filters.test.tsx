import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { OutlierFiltersPanel } from '@/components/dashboard/outlier-filters';
import type { OutlierFilters } from '@/lib/api/dashboard';

jest.mock('@/lib/contexts/locale-context', () => ({ useLocale: jest.fn() }));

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

  beforeEach(() => {
    jest.clearAllMocks();
  });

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

  it('calls onFiltersChange when video type (Tipo de Vídeo) changed', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const typeSelect = screen.getByLabelText('Tipo de Vídeo');
    fireEvent.change(typeSelect, { target: { value: 'short' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ is_short: true })
    );
  });

  it('calls onFiltersChange when sort_by changed', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const sortBySelect = document.getElementById('sort-by');
    expect(sortBySelect).toBeInTheDocument();
    fireEvent.change(sortBySelect!, { target: { value: 'total_views' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ sort_by: 'total_views' })
    );
  });

  it('calls onFiltersChange when sort_order changed', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const sortByParent = document.getElementById('sort-by')?.parentElement;
    const sortOrderSelect = sortByParent?.querySelectorAll('select')[1];
    expect(sortOrderSelect).toBeInTheDocument();
    fireEvent.change(sortOrderSelect!, { target: { value: 'asc' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ sort_order: 'asc' })
    );
  });

  it('calls onFiltersChange when limit changed', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const limitSelect = screen.getByLabelText('Limite de Resultados');
    fireEvent.change(limitSelect, { target: { value: '200' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ limit: 200 })
    );
  });

  it('calls onFiltersChange when min VPH and search changed', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    fireEvent.click(screen.getByText('Filtros Avançados'));
    const minVphInput = screen.getByLabelText('VPH Mínimo');
    fireEvent.change(minVphInput, { target: { value: '1000' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ min_vph: 1000 })
    );
    const searchInput = screen.getByLabelText('Buscar no Título');
    fireEvent.change(searchInput, { target: { value: 'tutorial' } });
    expect(defaultProps.onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ search: 'tutorial' })
    );
  });

  it('calls onResetFilters when "Limpar filtros" clicked and filters are active', () => {
    const propsWithActiveFilters = {
      ...defaultProps,
      filters: { ...defaultProps.filters, channel_id: '1', min_vph: 500 } as OutlierFilters,
    };
    render(<OutlierFiltersPanel {...propsWithActiveFilters} />);
    const clearFiltersBtn = screen.getByText('Limpar filtros');
    fireEvent.click(clearFiltersBtn);
    expect(defaultProps.onResetFilters).toHaveBeenCalled();
  });

  it('calls onExportCSV when export button clicked and onExportCSV provided', () => {
    const onExportCSV = jest.fn();
    render(<OutlierFiltersPanel {...defaultProps} onExportCSV={onExportCSV} />);
    const exportBtn = screen.getByText('Exportar CSV');
    fireEvent.click(exportBtn);
    expect(onExportCSV).toHaveBeenCalled();
  });

  it('toggles expanded state when clicking Filtros Avançados', () => {
    render(<OutlierFiltersPanel {...defaultProps} />);
    expect(screen.queryByLabelText('Canal')).not.toBeInTheDocument();
    fireEvent.click(screen.getByText('Filtros Avançados'));
    expect(screen.getByLabelText('Canal')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Filtros Avançados'));
    expect(screen.queryByLabelText('Canal')).not.toBeInTheDocument();
  });
});
