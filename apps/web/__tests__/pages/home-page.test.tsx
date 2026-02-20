import { render } from '@testing-library/react';
import '@testing-library/jest-dom';
import HomePage from '@/app/(landing)/page';

describe('HomePage', () => {
  it('renders landing page components', () => {
    const { container } = render(<HomePage />);
    
    // Verifica que a página renderiza (não é null)
    expect(container.firstChild).not.toBeNull();
  });

  it('renders main element', () => {
    const { container } = render(<HomePage />);
    
    const main = container.querySelector('main');
    expect(main).toBeInTheDocument();
  });
});
