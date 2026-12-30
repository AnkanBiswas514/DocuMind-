import { useEffect, useRef, useState, useCallback } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import { useDocumentStore } from '../hooks/useDocumentStore';

// Configure PDF.js worker
pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString();

export function PDFViewer({
  documentId,
  currentPage,
  onPageChange,
  onSelection,
  searchQuery,
  highlights,
  scale = 1.0,
}) {
  const containerRef = useRef(null);
  const pdfRef = useRef(null);
  const pageRefs = useRef({});
  const renderTasks = useRef(new Map());
  const observerRef = useRef(null);
  const [pageCount, setPageCount] = useState(0);
  const [loading, setLoading] = useState(true);

  const { fetchPage } = useDocumentStore();

  // Load PDF document
  useEffect(() => {
    let mounted = true;

    const loadPDF = async () => {
      try {
        const pdf = await pdfjsLib.getDocument(`/api/documents/${documentId}/file`).promise;
        if (!mounted) return;

        pdfRef.current = pdf;
        setPageCount(pdf.numPages);
        setLoading(false);

        // Render initial page
        renderPage(currentPage);
      } catch (error) {
        console.error('Failed to load PDF:', error);
        setLoading(false);
      }
    };

    loadPDF();

    return () => {
      mounted = false;
      // Cancel pending render tasks
      renderTasks.current.forEach(task => task.cancel());
      renderTasks.current.clear();
    };
  }, [documentId]);

  // Render a specific page
  const renderPage = useCallback(async (pageNumber) => {
    if (!pdfRef.current || pageNumber < 1 || pageNumber > pageCount) return;

    // Cancel existing render for this page
    if (renderTasks.current.has(pageNumber)) {
      renderTasks.current.get(pageNumber).cancel();
    }

    try {
      const page = await pdfRef.current.getPage(pageNumber);
      const viewport = page.getViewport({ scale });

      const pageContainer = pageRefs.current[pageNumber];
      if (!pageContainer) return;

      const canvas = pageContainer.querySelector('canvas');
      const textLayerDiv = pageContainer.querySelector('.text-layer');

      if (!canvas || !textLayerDiv) return;

      // Set canvas size
      const context = canvas.getContext('2d');
      canvas.width = viewport.width * window.devicePixelRatio;
      canvas.height = viewport.height * window.devicePixelRatio;
      canvas.style.width = `${viewport.width}px`;
      canvas.style.height = `${viewport.height}px`;
      context.scale(window.devicePixelRatio, window.devicePixelRatio);

      // Render PDF page
      const renderTask = page.render({
        canvasContext: context,
        viewport,
      });

      renderTasks.current.set(pageNumber, renderTask);
      await renderTask.promise;
      renderTasks.current.delete(pageNumber);

      // Render text layer
      const textContent = await page.getTextContent();
      // pdfjs-dist v4+ uses different API for text layer
      try {
        // Try the newer API first
        if (typeof pdfjsLib.renderTextLayer === 'function') {
          await pdfjsLib.renderTextLayer({
            textContent,
            container: textLayerDiv,
            viewport,
            textDivs: [],
          });
        } else if (typeof pdfjsLib.renderTextLayer === 'object' && pdfjsLib.renderTextLayer.renderTextLayer) {
          await pdfjsLib.renderTextLayer.renderTextLayer({
            textContent,
            container: textLayerDiv,
            viewport,
            textDivs: [],
          });
        }
      } catch (e) {
        // Fallback: text layer might be rendered by PDF.js internally
        console.warn('Text layer rendering not available:', e);
      }

      // Apply highlights
      applyHighlights(pageNumber, textLayerDiv);
    } catch (error) {
      if (error.name !== 'RenderingCancelledException') {
        console.error(`Failed to render page ${pageNumber}:`, error);
      }
    }
  }, [pageCount, scale, highlights]);

  // Apply highlights to text layer
  const applyHighlights = (pageNumber, textLayerDiv) => {
    const docHighlights = highlights[documentId] || [];
    const pageHighlights = docHighlights.filter(h => h.page === pageNumber);

    pageHighlights.forEach(highlight => {
      const textDivs = textLayerDiv.querySelectorAll('.text-layer > div');
      textDivs.forEach(div => {
        if (div.textContent.includes(highlight.text.substring(0, 50))) {
          div.style.backgroundColor = getHighlightColor(highlight.color);
          div.style.borderRadius = '2px';
        }
      });
    });
  };

  // Lazy rendering with IntersectionObserver
  useEffect(() => {
    if (!containerRef.current) return;

    const options = {
      root: containerRef.current,
      rootMargin: '200px',
      threshold: 0.01,
    };

    observerRef.current = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const pageNum = parseInt(entry.target.dataset.pageNumber, 10);
          if (pageNum && !renderTasks.current.has(pageNum)) {
            renderPage(pageNum);
          }
        }
      });
    }, options);

    // Observe all page containers
    Object.values(pageRefs.current).forEach(container => {
      if (container) observerRef.current.observe(container);
    });

    return () => {
      if (observerRef.current) observerRef.current.disconnect();
    };
  }, [renderPage]);

  // Handle page change
  useEffect(() => {
    if (currentPage >= 1 && currentPage <= pageCount) {
      renderPage(currentPage);
      // Also render adjacent pages for smooth scrolling
      renderPage(currentPage - 1);
      renderPage(currentPage + 1);
    }
  }, [currentPage, pageCount, renderPage]);

  // Handle search highlights
  useEffect(() => {
    if (!searchQuery) return;

    Object.values(pageRefs.current).forEach(container => {
      const textLayerDiv = container.querySelector('.text-layer');
      if (!textLayerDiv) return;

      const textDivs = textLayerDiv.querySelectorAll('div');
      textDivs.forEach(div => {
        const text = div.textContent.toLowerCase();
        if (text.includes(searchQuery.toLowerCase())) {
          div.style.backgroundColor = 'rgba(34, 211, 238, 0.4)';
          div.style.borderRadius = '2px';
        }
      });
    });
  }, [searchQuery]);

  // Handle text selection
  useEffect(() => {
    const handleSelection = () => {
      const selection = window.getSelection();
      if (!selection.rangeCount) return;

      const range = selection.getRangeAt(0);
      const selectedText = selection.toString().trim();

      if (selectedText.length < 3) return;

      // Find which page the selection belongs to
      let container = range.commonAncestorContainer;
      if (container.nodeType === Node.TEXT_NODE) {
        container = container.parentElement;
      }

      let pageContainer = container.closest('[data-page-number]');
      if (pageContainer) {
        const pageNumber = parseInt(pageContainer.dataset.pageNumber, 10);
        const rect = range.getBoundingClientRect();
        onSelection({ text: selectedText, page: pageNumber, rect, documentId });
      }
    };

    document.addEventListener('selectionchange', handleSelection);
    return () => document.removeEventListener('selectionchange', handleSelection);
  }, [onSelection]);

  if (loading) {
    return (
      <div className="pdf-viewer-loading" role="status" aria-label="Loading PDF">
        <div className="skeleton" style={{ width: '100%', height: '400px' }} />
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="pdf-viewer"
      role="region"
      aria-label="PDF Document"
      tabIndex={0}
    >
      {Array.from({ length: pageCount }, (_, i) => i + 1).map(pageNum => (
        <div
          key={pageNum}
          ref={(el) => { pageRefs.current[pageNum] = el; }}
          data-page-number={pageNum}
          className="pdf-page-container"
          style={{ 
            marginBottom: '16px',
            transition: 'box-shadow var(--transition-normal)',
            boxShadow: currentPage === pageNum 
              ? '0 0 0 2px var(--accent-mint), 0 0 20px rgba(52, 211, 153, 0.3)' 
              : 'none',
          }}
        >
          <div className="pdf-page" style={{ position: 'relative' }}>
            <canvas className="pdf-canvas" />
            <div className="text-layer" style={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              pointerEvents: 'none',
            }}>
              {/* Text layer rendered by PDF.js */}
            </div>
          </div>
          {/* Page number indicator */}
          <div className="page-indicator" style={{
            textAlign: 'center',
            padding: '8px',
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
          }}>
            Page {pageNum}
          </div>
        </div>
      ))}
    </div>
  );
}

function getHighlightColor(color) {
  switch (color) {
    case 'yellow': return 'var(--highlight-yellow-bg)';
    case 'blue': return 'var(--highlight-blue-bg)';
    case 'green': return 'var(--highlight-green-bg)';
    case 'red': return 'var(--highlight-red-bg)';
    default: return 'var(--highlight-yellow-bg)';
  }
}