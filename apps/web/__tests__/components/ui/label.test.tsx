import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { Label } from '@/components/ui/label';

describe('Label', () => {
  it('renders with default styles', () => {
    render(<Label>Test Label</Label>);
    
    const label = screen.getByText('Test Label');
    expect(label).toBeInTheDocument();
    expect(label).toHaveClass('text-sm', 'font-medium', 'leading-none');
  });

  it('applies custom className', () => {
    render(<Label className="custom-class">Test Label</Label>);
    
    const label = screen.getByText('Test Label');
    expect(label).toHaveClass('custom-class');
  });

  it('passes through additional props', () => {
    render(
      <Label
        data-testid="custom-label"
        htmlFor="test-input"
        id="label-id"
      >
        Test Label
      </Label>
    );
    
    const label = screen.getByTestId('custom-label');
    expect(label).toHaveAttribute('for', 'test-input');
    expect(label).toHaveAttribute('id', 'label-id');
  });

  it('associates with input element', () => {
    render(
      <div>
        <Label htmlFor="test-input">Test Label</Label>
        <input id="test-input" type="text" />
      </div>
    );
    
    const label = screen.getByText('Test Label');
    const input = screen.getByRole('textbox');
    
    expect(label).toHaveAttribute('for', 'test-input');
    expect(input).toHaveAttribute('id', 'test-input');
  });

  it('handles click events', () => {
    const handleClick = jest.fn();
    render(<Label onClick={handleClick}>Clickable Label</Label>);
    
    const label = screen.getByText('Clickable Label');
    label.click();
    
    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it('has correct default styles for disabled peer', () => {
    render(
      <div>
        <Label>Test Label</Label>
        <input disabled className="peer" type="text" />
      </div>
    );
    
    const label = screen.getByText('Test Label');
    expect(label).toHaveClass('peer-disabled:cursor-not-allowed', 'peer-disabled:opacity-70');
  });

  it('supports different HTML attributes', () => {
    render(
      <Label
        aria-label="Screen reader label"
        title="Tooltip text"
        data-custom="custom-value"
      >
        Test Label
      </Label>
    );
    
    const label = screen.getByText('Test Label');
    expect(label).toHaveAttribute('aria-label', 'Screen reader label');
    expect(label).toHaveAttribute('title', 'Tooltip text');
    expect(label).toHaveAttribute('data-custom', 'custom-value');
  });

  it('renders as different element when asChild is used', () => {
    render(
      <Label asChild>
        <div>Custom Label Element</div>
      </Label>
    );
    
    const label = screen.getByText('Custom Label Element');
    expect(label.tagName).toBe('DIV');
  });

  it('has data-slot attribute', () => {
    render(<Label>Test Label</Label>);
    
    const label = screen.getByText('Test Label');
    expect(label).toHaveAttribute('data-slot', 'label');
  });
});
