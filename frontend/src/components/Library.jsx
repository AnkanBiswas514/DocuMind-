import { useState, useRef, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useDocumentStore } from '../hooks/useDocumentStore';
import { useUIStore } from '../hooks/useUIStore';

export function Library() {
  const navigate = useNavigate();
  const { documents, fetchDocuments, uploadDocuments, deleteDocument } = useDocumentStore();
  const { addToast } = useUIStore();

  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({});
  const fileInputRef = useRef(null);

  // Load documents on mount
  const handleMount = useCallback(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  // Handle file drop
  const handleDrop = useCallback(async (e) => {
    e.preventDefault();
    setDragActive(false);

    const files = Array.from(e.dataTransfer.files).filter(f => f.type === 'application/pdf');
    if (files.length === 0) {
      addToast({ type: 'error', message: 'Please drop PDF files only' });
      return;
    }

    await handleUpload(files);
  }, [addToast]);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
    setDragActive(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    setDragActive(false);
  }, []);

  // Handle file input change
  const handleFileChange = useCallback(async (e) => {
    const files = Array.from(e.target.files).filter(f => f.type === 'application/pdf');
    if (files.length === 0) return;

    await handleUpload(files);
    e.target.value = '';
  }, []);

  const handleUpload = async (files) => {
    setUploading(true);
    const progressMap = {};
    files.forEach(f => { progressMap[f.name] = 0; });
    setUploadProgress(progressMap);

    try {
      const results = await uploadDocuments(files, (progress) => {
        // Update progress for all files (simplified - shows overall progress)
        setUploadProgress(prev => ({
          ...prev,
          ...Object.fromEntries(files.map(f => [f.name, progress.percent]))
        }));
      });

      results.forEach(result => {
        if (result.success) {
          addToast({ type: 'success', message: `Uploaded: ${result.filename}` });
        } else {
          addToast({ type: 'error', message: `Failed: ${result.filename} - ${result.error}` });
        }
      });
    } catch (error) {
      addToast({ type: 'error', message: 'Upload failed' });
    } finally {
      setUploading(false);
      setUploadProgress({});
    }
  };

  const handleDelete = async (id, filename) => {
    if (!confirm(`Delete "${filename}"? This cannot be undone.`)) return;

    try {
      await deleteDocument(id);
      addToast({ type: 'success', message: 'Document deleted' });
    } catch (error) {
      addToast({ type: 'error', message: 'Failed to delete document' });
    }
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  const getProgressPercent = (doc) => {
    if (!doc.last_read_page || !doc.page_count) return 0;
    return Math.round((doc.last_read_page / doc.page_count) * 100);
  };

  return (
    <div className="library" style={{
      minHeight: '100vh',
      display: 'flex',
      flexDirection: 'column',
    }}>
      {/* Drop Zone */}
      <div
        className={`drop-zone glass-card ${dragActive ? 'active' : ''} ${uploading ? 'uploading' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => fileInputRef.current?.click()}
        style={{
          padding: 'var(--space-10)',
          textAlign: 'center',
          border: '2px dashed var(--glass-border)',
          borderRadius: 'var(--radius-xl)',
          margin: 'var(--space-6)',
          transition: 'all var(--transition-normal)',
          cursor: 'pointer',
        }}
        role="button"
        tabIndex={0}
        aria-label="Drop zone for PDF upload"
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click(); }}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />

        <div style={{ fontSize: '3rem', marginBottom: 'var(--space-4)' }}>📄</div>
        <h2 style={{ fontSize: '1.5rem', fontWeight: 600, marginBottom: 'var(--space-2)' }}>
          Drop PDFs here or click to browse
        </h2>
        <p style={{ color: 'var(--text-secondary)', marginBottom: 'var(--space-6)' }}>
          Supports multiple files. Max 200MB each.
        </p>

        {uploading && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)', maxWidth: '400px', margin: '0 auto' }}>
            {Object.entries(uploadProgress).map(([name, progress]) => (
              <div key={name} style={{ textAlign: 'left' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.875rem', marginBottom: '4px' }}>
                  <span className="truncate" style={{ maxWidth: '250px' }}>{name}</span>
                  <span>{Math.round(progress)}%</span>
                </div>
                <div style={{ height: '4px', background: 'var(--bg-base)', borderRadius: 'var(--radius-full)', overflow: 'hidden' }}>
                  <div style={{
                    width: `${progress}%`,
                    height: '100%',
                    background: 'linear-gradient(90deg, var(--accent-cyan), var(--accent-violet))',
                    transition: 'width 0.3s ease',
                  }} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Document Grid */}
      <main style={{ flex: 1, padding: '0 var(--space-6) var(--space-6)' }}>
        {documents.length === 0 ? (
          <div className="empty-state glass-card" style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            minHeight: '400px',
            textAlign: 'center',
            padding: 'var(--space-12)',
          }}>
            <div style={{ fontSize: '4rem', marginBottom: 'var(--space-6)', opacity: 0.5 }}>📚</div>
            <h2 style={{ fontSize: '1.5rem', fontWeight: 600, marginBottom: 'var(--space-2)' }}>
              No documents yet
            </h2>
            <p style={{ color: 'var(--text-secondary)', marginBottom: 'var(--space-6)', maxWidth: '400px' }}>
              Upload your first textbook, lecture notes, or research paper to get started.
            </p>
            <button
              onClick={() => fileInputRef.current?.click()}
              className="btn btn-primary"
              style={{ padding: 'var(--space-3) var(--space-8)', fontSize: '1rem' }}
            >
              Upload PDF
            </button>
          </div>
        ) : (
          <div className="document-grid" style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
            gap: 'var(--space-4)',
          }}>
            {documents.map(doc => (
              <DocumentCard
                key={doc.id}
                document={doc}
                onOpen={() => navigate(`/read/${doc.id}`)}
                onDelete={() => handleDelete(doc.id, doc.filename)}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}

function DocumentCard({ document, onOpen, onDelete }) {
  const { reducedMotion } = useUIStore();
  const progress = document.last_read_page && document.page_count
    ? Math.round((document.last_read_page / document.page_count) * 100)
    : 0;

  const statusColors = {
    processing: 'var(--accent-cyan)',
    ready: 'var(--accent-mint)',
    failed: 'var(--accent-red)',
  };

  return (
    <Link to={`/read/${document.id}`} onClick={(e) => { e.preventDefault(); onOpen(); }} className="document-card glass-card" style={{
      display: 'flex',
      flexDirection: 'column',
      padding: 'var(--space-4)',
      textDecoration: 'none',
      color: 'inherit',
      transition: reducedMotion ? 'none' : 'all var(--transition-normal)',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 'var(--space-3)' }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          <h3 className="truncate" style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '4px' }}>
            {document.title}
          </h3>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
            {document.filename}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 'var(--space-1)' }}>
          <span className="badge" style={{ background: `${statusColors[document.status]}20`, color: statusColors[document.status] }}>
            {document.status}
          </span>
          <button
            onClick={(e) => { e.preventDefault(); e.stopPropagation(); onDelete(); }}
            className="btn btn-ghost btn-icon"
            style={{ padding: 'var(--space-1)', opacity: 0 }}
            aria-label="Delete document"
          >
            ✕
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', gap: 'var(--space-4)', marginBottom: 'var(--space-3)', fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
        <span>{document.page_count} pages</span>
        <span>•</span>
        <span>Added {formatDate(document.created_at)}</span>
      </div>

      {document.last_read_page && (
        <div style={{ marginBottom: 'var(--space-3)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', marginBottom: '4px' }}>
            <span>Progress</span>
            <span>{progress}% (p. {document.last_read_page})</span>
          </div>
          <div style={{ height: '4px', background: 'var(--bg-base)', borderRadius: 'var(--radius-full)', overflow: 'hidden' }}>
            <div style={{
              width: `${progress}%`,
              height: '100%',
              background: 'linear-gradient(90deg, var(--accent-cyan), var(--accent-mint))',
              transition: reducedMotion ? 'none' : 'width 0.5s ease',
            }} />
          </div>
        </div>
      )}

      {document.has_text_layer_ratio < 0.5 && (
        <div className="warning-badge" style={{
          display: 'flex',
          alignItems: 'center',
          gap: 'var(--space-2)',
          padding: 'var(--space-2) var(--space-3)',
          background: 'var(--accent-amber-dim)',
          border: '1px solid var(--accent-amber)',
          borderRadius: 'var(--radius-md)',
          fontSize: '0.75rem',
          color: 'var(--accent-amber)',
        }}>
          <span>⚠</span>
          <span>Scanned pages detected. OCR isn't supported yet.</span>
        </div>
      )}
    </Link>
  );
}

function formatDate(dateString) {
  return new Date(dateString).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}