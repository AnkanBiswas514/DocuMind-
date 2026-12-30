import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { SelectionToolbar } from './SelectionToolbar';

describe('SelectionToolbar', () => {
  const mockSelection = {
    text: 'Selected text for testing',
    page: 5,
    rect: { x: 100, y: 200, width: 200, height: 20 },
    documentId: 'test-doc-id',
  };

  const mockOnAction = vi.fn();
  const mockOnClose = vi.fn();

  it('renders when open with selection', () => {
    render(
      <SelectionToolbar
        isOpen={true}
        position={mockSelection.rect}
        selection={mockSelection}
        onAction={mockOnAction}
        onClose={mockOnClose}
      />
    );

    expect(screen.getByRole('menu')).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /💡/ })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /❓/ })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /🔬/ })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /🖍️/ })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /📝/ })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /📋/ })).toBeInTheDocument();
  });

  it('does not render when closed', () => {
    render(
      <SelectionToolbar
        isOpen={false}
        position={mockSelection.rect}
        selection={mockSelection}
        onAction={mockOnAction}
        onClose={mockOnClose}
      />
    );

    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
  });

  it('calls onAction when explain button clicked', () => {
    render(
      <SelectionToolbar
        isOpen={true}
        position={mockSelection.rect}
        selection={mockSelection}
        onAction={mockOnAction}
        onClose={mockOnClose}
      />
    );

    fireEvent.click(screen.getByRole('menuitem', { name: /💡/ }));
    expect(mockOnAction).toHaveBeenCalledWith('explain');
    expect(mockOnClose).toHaveBeenCalled();
  });

  it('calls onAction when ask button clicked', () => {
    render(
      <SelectionToolbar
        isOpen={true}
        position={mockSelection.rect}
        selection={mockSelection}
        onAction={mockOnAction}
        onClose={mockOnClose}
      />
    );

    fireEvent.click(screen.getByRole('menuitem', { name: /❓/ }));
    expect(mockOnAction).toHaveBeenCalledWith('ask');
    expect(mockOnClose).toHaveBeenCalled();
  });

  it('shows color picker when highlight clicked', () => {
    render(
      <SelectionToolbar
        isOpen={true}
        position={mockSelection.rect}
        selection={mockSelection}
        onAction={mockOnAction}
        onClose={mockOnClose}
      />
    );

    fireEvent.click(screen.getByRole('menuitem', { name: /🖍️/ }));
    // Color options have title attributes
    expect(screen.getByTitle(/important/i)).toBeInTheDocument();
    expect(screen.getByTitle(/doubt/i)).toBeInTheDocument();
    expect(screen.getByTitle(/understood/i)).toBeInTheDocument();
    expect(screen.getByTitle(/revise/i)).toBeInTheDocument();
  });
});