import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { Input } from '@/components/ui/input';

describe('Input', () => {
  it('renders with default props', () => {
    render(<Input placeholder="Enter text" />);
    
    const input = screen.getByPlaceholderText('Enter text');
    expect(input).toBeInTheDocument();
    expect(input).toHaveClass('flex', 'h-10', 'w-full', 'rounded-lg', 'border');
  });

  it('applies custom className', () => {
    render(<Input className="custom-class" />);
    
    const input = screen.getByRole('textbox');
    expect(input).toHaveClass('custom-class');
  });

  it('handles different input types', () => {
    const { rerender } = render(<Input type="text" />);
    
    let input = screen.getByRole('textbox');
    expect(input).toHaveAttribute('type', 'text');

    rerender(<Input type="email" />);
    input = screen.getByRole('textbox');
    expect(input).toHaveAttribute('type', 'email');

    rerender(<Input type="password" />);
    input = screen.getByDisplayValue('');
    expect(input).toHaveAttribute('type', 'password');

    rerender(<Input type="number" />);
    input = screen.getByDisplayValue('');
    expect(input).toHaveAttribute('type', 'number');
  });

  it('handles value changes', () => {
    const handleChange = jest.fn();
    render(<Input value="initial" onChange={handleChange} />);
    
    const input = screen.getByDisplayValue('initial');
    fireEvent.change(input, { target: { value: 'new value' } });
    
    expect(handleChange).toHaveBeenCalledTimes(1);
  });

  it('can be disabled', () => {
    render(<Input disabled />);
    
    const input = screen.getByRole('textbox');
    expect(input).toBeDisabled();
    expect(input).toHaveClass('disabled:cursor-not-allowed', 'disabled:opacity-50');
  });

  it('handles focus and blur events', () => {
    const handleFocus = jest.fn();
    const handleBlur = jest.fn();
    
    render(<Input onFocus={handleFocus} onBlur={handleBlur} />);
    
    const input = screen.getByRole('textbox');
    fireEvent.focus(input);
    fireEvent.blur(input);
    
    expect(handleFocus).toHaveBeenCalledTimes(1);
    expect(handleBlur).toHaveBeenCalledTimes(1);
  });

  it('passes through additional props', () => {
    render(
      <Input
        data-testid="custom-input"
        name="test-input"
        id="test-id"
        maxLength={10}
        required
      />
    );
    
    const input = screen.getByTestId('custom-input');
    expect(input).toHaveAttribute('name', 'test-input');
    expect(input).toHaveAttribute('id', 'test-id');
    expect(input).toHaveAttribute('maxlength', '10');
    expect(input).toBeRequired();
  });

  it('has correct default styles', () => {
    render(<Input />);
    
    const input = screen.getByRole('textbox');
    expect(input).toHaveClass(
      'flex',
      'h-10',
      'w-full',
      'rounded-lg',
      'border',
      'border-border',
      'bg-surface',
      'px-3',
      'py-2',
      'text-base',
      'text-foreground',
      'ring-offset-surface',
      'placeholder:text-muted-foreground',
      'focus-visible:outline-none',
      'focus-visible:ring-2',
      'focus-visible:ring-ring',
      'focus-visible:ring-offset-2',
      'disabled:cursor-not-allowed',
      'disabled:opacity-50',
      'md:text-sm'
    );
  });

  it('handles placeholder text', () => {
    render(<Input placeholder="Placeholder text" />);
    
    const input = screen.getByPlaceholderText('Placeholder text');
    expect(input).toBeInTheDocument();
    expect(input).toHaveAttribute('placeholder', 'Placeholder text');
  });

  it('supports readonly attribute', () => {
    render(<Input readOnly value="readonly value" />);
    
    const input = screen.getByDisplayValue('readonly value');
    expect(input).toHaveAttribute('readonly');
    expect(input).toBeValid();
  });
});
