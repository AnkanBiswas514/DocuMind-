import { useEffect, useRef, useState } from 'react';
import { useUIStore } from '../hooks/useUIStore';
import { useDocumentStore } from '../hooks/useDocumentStore';

const ACTIONS = [
  { id: 'explain', label: 'Explain', icon: '💡', shortcut: 'E' },
  { id: 'ask', label: 'Ask', icon: '❓', shortcut: 'A' },
  { id: 'elaborate', label: 'Elaborate', icon: '🔬', shortcut: 'L' },
  { id: 'highlight', label: 'Highlight', icon: '🖍️', shortcut: 'H' },
  { id: 'note', label: 'Note', icon: '📝', shortcut: 'N' },
  { id: 'copy', label: 'Copy', icon: '📋', shortcut: 'C' },
];

const HIGHLIGHT_COLORS = [
  { id: 'yellow', label: 'Important', color: 'var(--highlight-yellow)' },
  { id: 'blue', label: 'Doubt', color: 'var(--highlight-blue)' },
  { id: 'green', label: 'Understood', color: 'var(--highlight-green)' },
  { id: 'red', label: 'Revise', color: 'var(--highlight-red)' },
];

export function SelectionToolbar({
  isOpen,
  position,
  selection,
  onAction,
  onClose,
}) {
  const { reducedMotion } = useUIStore();
  const { createHighlight } = useDocumentStore();
  const [showColorPicker, setShowColorPicker] = useState(false);
  const [showNoteInput, setShowNoteInput] = useState(false);
  const [noteText, setNoteText] = useState('');
  const toolbarRef = useRef(null);
  const colorPickerRef = useRef(null);
  const noteInputRef = useRef(null);

  // Handle click outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (toolbarRef.current && !toolbarRef.current.contains(e.target)) {
        onClose();
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      document.addEventListener('keydown', handleKeyDown);
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  // Handle keyboard shortcuts
  const handleKeyDown = (e) => {
    if (!isOpen) return;

    const action = ACTIONS.find(a => a.shortcut.toLowerCase() === e.key.toLowerCase());
    if (action) {
      e.preventDefault();
      handleAction(action.id);
    }

    if (e.key === 'Escape') {
      onClose();
    }
  };

  const handleAction = async (actionId) => {
    switch (actionId) {
      case 'explain':
      case 'ask':
      case 'elaborate':
        onAction(actionId);
        onClose();
        break;

      case 'highlight':
        setShowColorPicker(true);
        break;

      case 'note':
        setShowNoteInput(true);
        setTimeout(() => noteInputRef.current?.focus(), 0);
        break;

      case 'copy':
        navigator.clipboard.writeText(selection.text);
        onClose();
        break;
    }
  };

  const handleColorSelect = async (color) => {
    try {
      await createHighlight(selection.documentId, {
        page: selection.page,
        text: selection.text,
        color,
        note: noteText || undefined,
      });
      setShowColorPicker(false);
      setShowNoteInput(false);
      setNoteText('');
      onClose();
    } catch (error) {
      console.error('Failed to create highlight:', error);
    }
  };

  const handleNoteSave = async () => {
    if (!noteText.trim()) return;
    await handleColorSelect('yellow'); // Default color for notes
  };

  if (!isOpen || !selection) return null;

  // Calculate position
  const { x, y, width: selWidth, height: selHeight } = position;
  const toolbarWidth = 320;
  const toolbarHeight = showColorPicker ? 120 : (showNoteInput ? 140 : 56);

  let left = x + selWidth / 2 - toolbarWidth / 2;
  let top = y - toolbarHeight - 8;

  // Clamp to viewport
  left = Math.max(8, Math.min(left, window.innerWidth - toolbarWidth - 8));

  // Flip below if not enough space above
  if (top < 8) {
    top = y + selHeight + 8;
  }

  const style = {
    position: 'fixed',
    left: `${left}px`,
    top: `${top}px`,
    zIndex: 200,
    pointerEvents: 'auto',
  };

  return (
    <div
      ref={toolbarRef}
      style={style}
      className="glass-toolbar selection-toolbar animate-scale-in"
      role="menu"
      aria-label="Selection actions"
    >
      {!showColorPicker && !showNoteInput ? (
        <div className="toolbar-actions" role="menubar" style={{ display: 'flex', gap: '4px', padding: '4px' }}>
          {ACTIONS.map(action => (
            <button
              key={action.id}
              role="menuitem"
              onClick={() => handleAction(action.id)}
              className="btn btn-ghost btn-icon toolbar-btn"
              style={{
                width: '40px',
                height: '40px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '1.125rem',
                borderRadius: 'var(--radius-sm)',
                transition: reducedMotion ? 'none' : 'all var(--transition-fast)',
              }}
              title={`${action.label} (${action.shortcut})`}
            >
              <span>{action.icon}</span>
            </button>
          ))}
        </div>
      ) : null}

      {showColorPicker && (
        <div className="color-picker" style={{ padding: '8px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {HIGHLIGHT_COLORS.map(c => (
              <button
                key={c.id}
                onClick={() => handleColorSelect(c.id)}
                className="color-option"
                style={{
                  width: '36px',
                  height: '36px',
                  borderRadius: 'var(--radius-sm)',
                  border: '2px solid transparent',
                  backgroundColor: c.color,
                  cursor: 'pointer',
                  opacity: 0.8,
                  transition: reducedMotion ? 'none' : 'all var(--transition-fast)',
                }}
                title={c.label}
              />
            ))}
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              onClick={() => setShowColorPicker(false)}
              className="btn btn-secondary btn-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {showNoteInput && (
        <div className="note-input" style={{ padding: '8px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <textarea
            ref={noteInputRef}
            value={noteText}
            onChange={(e) => setNoteText(e.target.value)}
            placeholder="Add a note..."
            style={{
              minHeight: '60px',
              padding: '8px',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--glass-border)',
              background: 'var(--bg-base)',
              color: 'var(--text-primary)',
              fontFamily: 'var(--font-ui)',
              fontSize: '0.875rem',
              resize: 'vertical',
            }}
          />
          <div style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
            <button
              onClick={() => { setShowNoteInput(false); setNoteText(''); }}
              className="btn btn-secondary btn-sm"
            >
              Cancel
            </button>
            <button
              onClick={handleNoteSave}
              className="btn btn-primary btn-sm"
            >
              Save Note
            </button>
          </div>
        </div>
      )}
    </div>
  );
}