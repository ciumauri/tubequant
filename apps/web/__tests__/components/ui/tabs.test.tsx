import React from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'

describe('Tabs', () => {
  it('renders list and triggers', () => {
    render(
      <Tabs defaultValue="tab1">
        <TabsList>
          <TabsTrigger value="tab1">Tab 1</TabsTrigger>
          <TabsTrigger value="tab2">Tab 2</TabsTrigger>
        </TabsList>
        <TabsContent value="tab1">Content 1</TabsContent>
        <TabsContent value="tab2">Content 2</TabsContent>
      </Tabs>
    )
    expect(screen.getByRole('tab', { name: 'Tab 1' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Tab 2' })).toBeInTheDocument()
    expect(screen.getByText('Content 1')).toBeInTheDocument()
    // Tab 2 content is in DOM but may be hidden when inactive (Radix)
    expect(screen.getByRole('tabpanel', { name: 'Tab 1' })).toHaveTextContent('Content 1')
  })

  it('shows content for default value', () => {
    render(
      <Tabs defaultValue="tab2">
        <TabsList>
          <TabsTrigger value="tab1">First</TabsTrigger>
          <TabsTrigger value="tab2">Second</TabsTrigger>
        </TabsList>
        <TabsContent value="tab1">First content</TabsContent>
        <TabsContent value="tab2">Second content</TabsContent>
      </Tabs>
    )
    expect(screen.getByText('Second content')).toBeInTheDocument()
  })

  it('switches content when trigger is clicked', async () => {
    render(
      <Tabs defaultValue="a">
        <TabsList>
          <TabsTrigger value="a">A</TabsTrigger>
          <TabsTrigger value="b">B</TabsTrigger>
        </TabsList>
        <TabsContent value="a">Content A</TabsContent>
        <TabsContent value="b">Content B</TabsContent>
      </Tabs>
    )
    expect(screen.getByText('Content A')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: 'B' }))
    expect(screen.getByText('Content B')).toBeInTheDocument()
  })

  it('applies className to TabsList', () => {
    render(
      <Tabs defaultValue="x">
        <TabsList className="custom-list">
          <TabsTrigger value="x">X</TabsTrigger>
        </TabsList>
        <TabsContent value="x">X content</TabsContent>
      </Tabs>
    )
    const list = screen.getByRole('tablist')
    expect(list).toHaveClass('custom-list')
  })
})
