import React from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'

describe('RadioGroup', () => {
  it('renders options', () => {
    render(
      <RadioGroup>
        <RadioGroupItem value="a" id="ra" />
        <RadioGroupItem value="b" id="rb" />
      </RadioGroup>
    )
    const radios = screen.getAllByRole('radio') as HTMLInputElement[]
    expect(radios).toHaveLength(2)
    expect(radios[0].value).toBe('a')
    expect(radios[1].value).toBe('b')
  })

  it('uses controlled value', () => {
    render(
      <RadioGroup value="b">
        <RadioGroupItem value="a" id="ra" />
        <RadioGroupItem value="b" id="rb" />
      </RadioGroup>
    )
    const inputs = screen.getAllByRole('radio') as HTMLInputElement[]
    const checked = inputs.find((r) => r.checked)
    expect(checked?.value).toBe('b')
  })

  it('calls onValueChange when option is selected', async () => {
    const onValueChange = jest.fn()
    render(
      <RadioGroup onValueChange={onValueChange}>
        <label><RadioGroupItem value="opt1" id="r1" /> Option 1</label>
        <label><RadioGroupItem value="opt2" id="r2" /> Option 2</label>
      </RadioGroup>
    )
    const second = screen.getAllByRole('radio')[1]
    await userEvent.click(second)
    expect(onValueChange).toHaveBeenCalledWith('opt2')
  })

  it('applies custom className to group', () => {
    const { container } = render(
      <RadioGroup className="custom-group">
        <RadioGroupItem value="x" id="rx" />
      </RadioGroup>
    )
    expect(container.firstChild).toHaveClass('custom-group')
  })
})
