import { render, screen } from '@testing-library/react';
import { ContentTypeDistribution } from '@/components/dashboard/charts/content-type-distribution';

describe('ContentTypeDistribution', () => {
  it('renders with correct data', () => {
    render(<ContentTypeDistribution shorts={30} longs={70} />);
    
    expect(screen.getByText('Distribuição por Tipo')).toBeInTheDocument();
    expect(screen.getByText('Shorts')).toBeInTheDocument();
    expect(screen.getByText('Vídeos Longos')).toBeInTheDocument();
  });

  it('renders with custom title', () => {
    render(<ContentTypeDistribution shorts={50} longs={50} title="Tipos de Conteúdo" />);
    
    expect(screen.getByText('Tipos de Conteúdo')).toBeInTheDocument();
  });

  it('renders with zero values', () => {
    render(<ContentTypeDistribution shorts={0} longs={0} />);
    
    expect(screen.getByText('Distribuição por Tipo')).toBeInTheDocument();
  });
});
