import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { PDFViewer } from './PDFViewer';
import { SelectionToolbar } from './SelectionToolbar';
import { TutorPanel } from './TutorPanel';
import { useDocumentStore } from '../hooks/useDocumentStore';
import { useUIStore } from '../hooks/useUIStore';

export function Workspace() {
  const { documentId } = useParams();
  const navigate = useNavigate();
  const {
    currentDocument,
    fetchDocument,
    fetchPage,
    updateProgress,
    fetchHighlights,
    highlights,
  } = useDocumentStore();
  const { dividerPosition, setDividerPosition, reducedMotion } = useUIStore();

  const [page, setPage] = useState(1);
  const [scale, setScale] = useState(1.0);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [selection, setSelection] = useState(null);
  const [toolbarPosition, setToolbarPosition] = useState({ x: 0, y: 0, width: 0, height: 0 });
  const [showSearch, setShowSearch] = useState(false);

  const pdfViewerRef = useRef(null);
  const dividerRef = useRef(null);
  const isDraggingDivider = useRef(false);
  const tutorPanelRef = useRef(null);

  // Load document on mount
  useEffect(() => {
    const loadDocument = async () => {
      const doc = await fetchDocument(documentId);
      if (doc) {
        setPage(doc.last_read_page || 1);
        await fetchHighlights(documentId);
      }
    };
    loadDocument();
  }, [documentId, fetchDocument, fetchHighlights]);

  // Save progress on page change
  useEffect(() => {
    if (currentDocument && page !== currentDocument.last_read_page) {
      const debounceTimer = setTimeout(() => {
        updateProgress(documentId, page);
      }, 1000);
      return () => clearTimeout(debounceTimer);
    }
  }, [page, documentId, currentDocument, updateProgress]);

  // Handle keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e) => {
      // Escape closes toolbar
      if (e.key === 'Escape') {
        setSelection(null);
      }

      // Ctrl/Cmd + K focuses tutor input
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        tutorPanelRef.current?.focusInput();
      }

      // / focuses search
      if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.target.matches('input, textarea')) {
        e.preventDefault();
        setShowSearch(true);
        setTimeout(() => document.getElementById('search-input')?.focus(), 0);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Handle divider drag
  const handleDividerMouseDown = useCallback((e) => {
    isDraggingDivider.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
    e.preventDefault();
  }, []);

  useEffect(() => {
    const handleMouseMove = (e) => {
      if (!isDraggingDivider.current) return;

      const container = dividerRef.current?.parentElement;
      if (!container) return;

      const rect = container.getBoundingClientRect();
      const newPosition = ((e.clientX - rect.left) / rect.width) * 100;
      setDividerPosition(Math.max(20, Math.min(80, newPosition)));
    };

    const handleMouseUp = () => {
      isDraggingDivider.current = false;
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);

    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [setDividerPosition]);

  // Handle selection from PDF viewer
  const handleSelection = useCallback((sel) => {
    setSelection(sel);
    setToolbarPosition(sel.rect);
  }, []);

  // Navigate to page (from citations)
  const navigateToPage = useCallback((pageNum) => {
    setPage(pageNum);
    // Scroll to page
    const pageEl = document.querySelector(`[data-page-number="${pageNum}"]`);
    if (pageEl) {
      pageEl.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
      // Highlight pulse
      pageEl.style.boxShadow = '0 0 0 2px var(--accent-mint)';
      setTimeout(() => { pageEl.style.boxShadow = ''; }, 1000);
    }
  }, [reducedMotion]);

  // Search
  const handleSearch = useCallback(async (query) => {
    setSearchQuery(query);
    if (!query.trim()) {
      setSearchResults([]);
      return;
    }
    const { searchDocument } = useDocumentStore.getState();
    const results = await searchDocument(documentId, query);
    setSearchResults(results);
  }, [documentId]);

  // Go to search result
  const goToSearchResult = useCallback((pageNum) => {
    navigateToPage(pageNum);
    setShowSearch(false);
  }, [navigateToPage]);

  if (!currentDocument) {
    return (
      <div className="workspace-loading" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: '100vh',
      }}>
        <div className="skeleton" style={{ width: '200px', height: '200px', borderRadius: '50%' }} />
      </div>
    );
  }

  return (
    <div className="workspace" style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100vh',
      overflow: 'hidden',
    }}>
      {/* Toolbar */}
      <header className="workspace-toolbar glass-toolbar" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 var(--space-4)',
        height: '56px',
        position: 'sticky',
        top: 0,
        zIndex: 50,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-4)' }}>
          <button
            onClick={() => navigate('/')}
            className="btn btn-ghost btn-icon"
            aria-label="Back to library"
          >
            ←
          </button>
          <h1 className="truncate" style={{
            fontSize: '1.125rem',
            fontWeight: 600,
            maxWidth: '300px',
          }}>
            {currentDocument.title}
          </h1>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          {/* Search */}
          <div className={`search-box ${showSearch ? 'open' : ''}`} style={{
            position: 'relative',
            display: 'flex',
            alignItems: 'center',
          }}>
            <button
              onClick={() => setShowSearch(!showSearch)}
              className="btn btn-ghost btn-icon"
              aria-label={showSearch ? 'Close search' : 'Search'}
            >
              🔍
            </button>
            {showSearch && (
              <input
                id="search-input"
                type="text"
                placeholder="Search in document..."
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                onBlur={(e) => { setTimeout(() => setShowSearch(false), 200); }}
                className="input"
                style={{
                  position: 'absolute',
                  right: '44px',
                  width: '240px',
                  padding: 'var(--space-1) var(--space-3)',
                }}
              />
            )}
          </div>

          {/* Page Navigation */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginLeft: 'var(--space-4)' }}>
            <button
              onClick={() => setPage(p => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="btn btn-ghost btn-icon"
              aria-label="Previous page"
            >
              ←
            </button>
            <input
              type="number"
              value={page}
              onChange={(e) => setPage(Math.max(1, Math.min(currentDocument.page_count, parseInt(e.target.value) || 1)))}
              min={1}
              max={currentDocument.page_count}
              className="input"
              style={{ width: '60px', textAlign: 'center', padding: 'var(--space-1)' }}
            />
            <span style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>of {currentDocument.page_count}</span>
            <button
              onClick={() => setPage(p => Math.min(currentDocument.page_count, p + 1))}
              disabled={page >= currentDocument.page_count}
              className="btn btn-ghost btn-icon"
              aria-label="Next page"
            >
              →
            </button>
          </div>

          {/* Zoom Controls */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-1)', marginLeft: 'var(--space-4)' }}>
            <button
              onClick={() => setScale(s => Math.max(0.5, s - 0.1))}
              className="btn btn-ghost btn-icon"
              aria-label="Zoom out"
            >
              −
            </button>
            <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', minWidth: '50px', textAlign: 'center' }}>
              {Math.round(scale * 100)}%
            </span>
            <button
              onClick={() => setScale(s => Math.min(3, s + 0.1))}
              className="btn btn-ghost btn-icon"
              aria-label="Zoom in"
            >
              +
            </button>
            <button
              onClick={() => setScale(1.0)}
              className="btn btn-ghost btn-sm"
              style={{ padding: 'var(--space-1) var(--space-2)', fontSize: '0.75rem' }}
            >
              Fit
            </button>
          </div>

          {/* Settings */}
          <button
            onClick={() => navigate('/settings')}
            className="btn btn-ghost btn-icon"
            aria-label="Settings"
          >
            ⚙
          </button>
        </div>
      </header>

      {/* Main Content */}
      <div className="workspace-main" style={{
        display: 'flex',
        flex: 1,
        overflow: 'hidden',
        position: 'relative',
      }}>
        {/* PDF Viewer Panel */}
        <div className="pdf-panel" style={{
          flex: `0 0 ${100 - dividerPosition}%`,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          minWidth: '300px',
        }}>
          <PDFViewer
            ref={pdfViewerRef}
            documentId={documentId}
            currentPage={page}
            onPageChange={setPage}
            onSelection={handleSelection}
            searchQuery={searchQuery}
            highlights={highlights}
            scale={scale}
          />
        </div>

        {/* Divider */}
        <div
          ref={dividerRef}
          onMouseDown={handleDividerMouseDown}
          className="divider"
          style={{
            width: '4px',
            background: 'transparent',
            cursor: 'col-resize',
            position: 'relative',
            zIndex: 10,
          }}
          aria-label="Resize panels"
        >
          <div style={{
            position: 'absolute',
            top: 0,
            bottom: 0,
            left: '50%',
            transform: 'translateX(-50%)',
            width: '1px',
            background: 'var(--glass-border)',
          }} />
        </div>

        {/* Tutor Panel */}
        <div className="tutor-panel-container" style={{
          flex: `0 0 ${dividerPosition}%`,
          minWidth: '320px',
          maxWidth: '600px',
          display: 'flex',
          flexDirection: 'column',
        }}>
          <TutorPanel
            ref={tutorPanelRef}
            documentId={documentId}
            selection={selection}
            onNavigateToPage={navigateToPage}
            dividerPosition={dividerPosition}
            onDividerChange={setDividerPosition}
          />
        </div>
      </div>

      {/* Selection Toolbar */}
      <SelectionToolbar
        isOpen={!!selection}
        position={toolbarPosition}
        selection={selection}
        onAction={(action) => {
          tutorPanelRef.current?.triggerAction(action);
        }}
        onClose={() => setSelection(null)}
      />

      {/* Search Results Dropdown */}
      {showSearch && searchResults.length > 0 && (
        <div className="search-results glass-card" style={{
          position: 'fixed',
          top: '70px',
          right: 'var(--space-4)',
          width: '320px',
          maxHeight: '400px',
          overflowY: 'auto',
          zIndex: 100,
          padding: 'var(--space-2)',
        }}>
          {searchResults.map((hit, i) => (
            <button
              key={i}
              onClick={() => goToSearchResult(hit.page)}
              className="search-result-item"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 'var(--space-2)',
                padding: 'var(--space-2) var(--space-3)',
                border: 'none',
                background: 'transparent',
                borderRadius: 'var(--radius-md)',
                textAlign: 'left',
                width: '100%',
                cursor: 'pointer',
                color: 'var(--text-primary)',
                fontSize: '0.8125rem',
              }}
            >
              <span style={{
                width: '28px',
                height: '28px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: 'var(--accent-cyan-dim)',
                color: 'var(--accent-cyan)',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.75rem',
                fontWeight: 600,
              }}>
                {hit.page}
              </span>
              <span className="truncate" style={{ flex: 1 }}>{hit.snippet}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}