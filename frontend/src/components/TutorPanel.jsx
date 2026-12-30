import { useState, useRef, useEffect, useCallback, useImperativeHandle, forwardRef } from 'react';
import { chatService } from '../services/chat';
import { useDocumentStore } from '../hooks/useDocumentStore';
import { useUIStore } from '../hooks/useUIStore';

const DIFFICULTIES = [
  { id: 'beginner', label: 'Beginner', icon: '🌱' },
  { id: 'intermediate', label: 'Intermediate', icon: '📚' },
  { id: 'advanced', label: 'Advanced', icon: '🎓' },
];

const SCOPES = [
  { id: 'selection', label: 'Selection', icon: '📍' },
  { id: 'chapter', label: 'Chapter', icon: '📖' },
  { id: 'document', label: 'Document', icon: '📄' },
];

function MessageBubble({ message, sources, grounded, onNavigateToPage }) {
  const { reducedMotion } = useUIStore();

  return (
    <div className={`message ${message.role}`} style={{
      display: 'flex',
      gap: 'var(--space-3)',
      flexDirection: isUser ? 'row-reverse' : 'row',
      animation: reducedMotion ? 'none' : 'slideUp var(--transition-normal)',
    }}>
      <div className="avatar" style={{
        width: '28px',
        height: '28px',
        borderRadius: '50%',
        background: isUser
          ? 'var(--accent-violet)'
          : 'linear-gradient(135deg, var(--accent-cyan), var(--accent-violet))',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: '0.75rem',
        flexShrink: 0,
      }}>
        {isUser ? '👤' : '🤖'}
      </div>
      <div className="message-content" style={{
        flex: 1,
        minWidth: 0,
        maxWidth: '85%',
      }}>
        <div className="message-text" style={{
          lineHeight: 1.6,
          whiteSpace: 'pre-wrap',
          padding: isUser ? 'var(--space-2) var(--space-3)' : 0,
          background: isUser ? 'var(--accent-violet-dim)' : 'transparent',
          borderRadius: isUser ? 'var(--radius-md)' : 0,
          border: isUser ? '1px solid var(--accent-violet)' : 'none',
        }}>
          {message.content}
        </div>
        {sources && sources.length > 0 && (
          <div className="message-sources" style={{
            marginTop: 'var(--space-2)',
            display: 'flex',
            flexWrap: 'wrap',
            gap: 'var(--space-1)',
          }}>
            {sources.map((source, i) => (
              <button
                key={i}
                onClick={() => onNavigateToPage(source.page)}
                className="citation-chip"
                style={{
                  padding: '2px 8px',
                  background: 'var(--bg-base)',
                  border: '1px solid var(--glass-border)',
                  borderRadius: 'var(--radius-full)',
                  fontSize: '0.7rem',
                  color: 'var(--accent-cyan)',
                  cursor: 'pointer',
                }}
              >
                p. {source.page}
              </button>
            ))}
          </div>
        )}
        {!grounded && sources && sources.length > 0 && (
          <p style={{ marginTop: 'var(--space-2)', color: 'var(--accent-amber)', fontSize: '0.75rem', fontStyle: 'italic' }}>
            Not from your document
          </p>
        )}
      </div>
    </div>
  );
}

function ConversationHistory({ conversations, activeId, onSelect, onDelete, onNew }) {
  const { reducedMotion } = useUIStore();

  if (conversations.length === 0) return null;

  return (
    <div className="conversation-history" style={{
      borderLeft: '1px solid var(--glass-border)',
      padding: 'var(--space-3)',
      maxHeight: '300px',
      overflowY: 'auto',
    }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginBottom: 'var(--space-3)',
        fontSize: '0.75rem',
        fontWeight: 600,
        color: 'var(--text-secondary)',
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
      }}>
        <span>History</span>
        <button onClick={onNew} className="btn btn-ghost btn-sm" style={{ padding: '2px 8px' }}>
          + New
        </button>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-1)' }}>
        {conversations.map(conv => (
          <button
            key={conv.id}
            onClick={() => onSelect(conv.id)}
            onContextMenu={(e) => {
              e.preventDefault();
              if (confirm('Delete this conversation?')) onDelete(conv.id, e);
            }}
            className={`conv-item ${activeId === conv.id ? 'active' : ''}`}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: 'var(--space-2) var(--space-3)',
              borderRadius: 'var(--radius-md)',
              background: activeId === conv.id
                ? 'var(--accent-cyan-dim)'
                : 'transparent',
              color: activeId === conv.id ? 'var(--accent-cyan)' : 'var(--text-secondary)',
              fontSize: '0.8125rem',
              cursor: 'pointer',
              textAlign: 'left',
              width: '100%',
              transition: reducedMotion ? 'none' : 'all var(--transition-fast)',
              border: activeId === conv.id ? '1px solid var(--accent-cyan)' : '1px solid transparent',
            }}
          >
            <span className="truncate" style={{ flex: 1 }}>
              {conv.title || `Conversation ${new Date(conv.created_at).toLocaleDateString()}`}
            </span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                if (confirm('Delete this conversation?')) onDelete(conv.id, e);
              }}
              className="btn btn-ghost btn-icon"
              style={{ padding: '2px', opacity: 0, transition: 'opacity var(--transition-fast)' }}
              aria-label="Delete conversation"
            >
              ✕
            </button>
          </button>
        ))}
      </div>
    </div>
  );
}

const TutorPanelInner = forwardRef(({
  documentId,
  selection,
  onNavigateToPage,
  dividerPosition,
  onDividerChange,
}, ref) => {
  const { reducedMotion } = useUIStore();
  const {
    conversations,
    messages,
    currentConversation,
    fetchConversations,
    fetchMessages,
    deleteConversation,
  } = useDocumentStore();

  const [activeConversationId, setActiveConversationId] = useState(null);
  const [difficulty, setDifficulty] = useState('intermediate');
  const [scope, setScope] = useState('selection');
  const [inputValue, setInputValue] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamedContent, setStreamedContent] = useState('');
  const [sources, setSources] = useState([]);
  const [grounded, setGrounded] = useState(true);
  const [showNewConversation, setShowNewConversation] = useState(false);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  // Load conversations on mount
  useEffect(() => {
    fetchConversations(documentId);
  }, [documentId, fetchConversations]);

  // Load messages when conversation changes
  useEffect(() => {
    if (activeConversationId) {
      fetchMessages(activeConversationId);
    } else {
      setMessages([]);
    }
  }, [activeConversationId, fetchMessages]);

  // Scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth' });
  }, [messages, streamedContent, reducedMotion]);

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleSend = useCallback(async (customQuestion = null, action = null) => {
    const question = customQuestion || inputValue.trim();
    if (!question && !selection?.text) return;

    if (isStreaming) return;

    setIsStreaming(true);
    setInputValue('');
    setStreamedContent('');
    setSources([]);
    setGrounded(true);

    const requestData = {
      document_id: documentId,
      action: customQuestion ? 'ask' : (action || 'explain'),
      selected_text: selection?.text,
      page: selection?.page,
      question: customQuestion ? question : undefined,
      scope,
      difficulty,
      conversation_id: activeConversationId,
    };

    try {
      for await (const event of chatService.streamChat(requestData)) {
        switch (event.type) {
          case 'conversation':
            if (!activeConversationId) {
              setActiveConversationId(event.conversation_id);
              fetchConversations(documentId);
            }
            break;

          case 'sources':
            setSources(event.sources || []);
            setGrounded(event.grounded);
            break;

          case 'token':
            setStreamedContent(prev => prev + event.text);
            break;

          case 'done':
            setIsStreaming(false);
            setStreamedContent('');
            break;

          case 'error':
            setIsStreaming(false);
            console.error('Chat error:', event.message);
            break;
        }
      }
    } catch (error) {
      if (error.name !== 'AbortError') {
        console.error('Chat failed:', error);
      }
      setIsStreaming(false);
    }
  }, [documentId, selection, scope, difficulty, activeConversationId, inputValue, fetchConversations]);

  // Expose handleSend via ref for external triggers (e.g., SelectionToolbar)
  useImperativeHandle(ref, () => ({
    triggerAction: (action) => {
      if (action === 'ask') {
        // For 'ask', focus the input so user can type their question
        inputRef.current?.focus();
      } else {
        handleSend(null, action);
      }
    },
    focusInput: () => inputRef.current?.focus(),
  }));

  const handleStop = () => {
    chatService.abort();
    setIsStreaming(false);
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setStreamedContent('');
    setSources([]);
    inputRef.current?.focus();
  };

  const handleConversationSelect = (conversationId) => {
    setActiveConversationId(conversationId);
  };

  const handleDeleteConversation = async (conversationId, e) => {
    e.stopPropagation();
    if (confirm('Delete this conversation?')) {
      await deleteConversation(conversationId);
      if (activeConversationId === conversationId) {
        handleNewConversation();
      }
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // Render messages
  const renderMessages = () => {
    return messages.map(msg => (
      <MessageBubble
        key={msg.id}
        message={msg}
        sources={msg.sources}
        grounded={msg.grounded}
        onNavigateToPage={onNavigateToPage}
      />
    ));
  };

  return (
    <div className="tutor-panel glass-strong gradient-border" style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      minWidth: '320px',
      maxWidth: '600px',
    }}>
      {/* Divider Handle */}
      <div
        className="divider-handle"
        onMouseDown={startDrag}
        style={{
          position: 'absolute',
          left: '-4px',
          top: 0,
          bottom: 0,
          width: '8px',
          cursor: 'col-resize',
          zIndex: 10,
        }}
        aria-label="Resize tutor panel"
      >
        <div style={{
          width: '2px',
          height: '40px',
          margin: 'auto',
          background: 'var(--glass-border)',
          borderRadius: '1px',
        }} />
      </div>

      {/* Header */}
      <div className="tutor-header" style={{
        padding: 'var(--space-4)',
        borderBottom: '1px solid var(--glass-border)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-3)',
      }}>
        {/* Selection Context */}
        {selection && (
          <div className="selection-context" style={{
            padding: 'var(--space-3)',
            background: 'var(--accent-cyan-dim)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--accent-cyan)',
            fontSize: '0.8125rem',
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
              <span style={{ fontWeight: 500, color: 'var(--accent-cyan)' }}>
                Selected (p. {selection.page})
              </span>
            </div>
            <p className="truncate-2" style={{ color: 'var(--text-secondary)' }}>
              "{selection.text.substring(0, 200)}"
            </p>
          </div>
        )}

        {/* Controls */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)', alignItems: 'center' }}>
          {/* Scope Selector */}
          <div style={{ display: 'flex', gap: 'var(--space-1)', background: 'var(--bg-base)', padding: '2px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
            {SCOPES.map(s => (
              <button
                key={s.id}
                onClick={() => setScope(s.id)}
                className={`scope-btn ${scope === s.id ? 'active' : ''}`}
                style={{
                  padding: 'var(--space-1) var(--space-3)',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  background: scope === s.id ? 'var(--accent-cyan)' : 'transparent',
                  color: scope === s.id ? 'var(--text-inverse)' : 'var(--text-secondary)',
                  fontSize: '0.75rem',
                  fontWeight: 500,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  transition: reducedMotion ? 'none' : 'all var(--transition-fast)',
                }}
              >
                <span>{s.icon}</span>
                <span>{s.label}</span>
              </button>
            ))}
          </div>

          {/* Difficulty Selector */}
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="select input"
            style={{ minWidth: '140px', padding: 'var(--space-1) var(--space-3)' }}
          >
            {DIFFICULTIES.map(d => (
              <option key={d.id} value={d.id}>
                {d.icon} {d.label}
              </option>
            ))}
          </select>

          {/* New Conversation */}
          <button
            onClick={handleNewConversation}
            className="btn btn-ghost btn-sm"
            style={{ marginLeft: 'auto' }}
          >
            + New
          </button>
        </div>
      </div>

      {/* Messages Area */}
      <div className="messages-area" style={{
        flex: 1,
        overflowY: 'auto',
        padding: 'var(--space-4)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-4)',
      }}>
        {/* Sources Banner */}
        {sources.length > 0 && (
          <div className="sources-banner" style={{
            padding: 'var(--space-3)',
            background: grounded ? 'var(--accent-mint-dim)' : 'var(--accent-amber-dim)',
            border: `1px solid ${grounded ? 'var(--accent-mint)' : 'var(--accent-amber)'}`,
            borderRadius: 'var(--radius-md)',
            fontSize: '0.8125rem',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', marginBottom: 'var(--space-2)' }}>
              <span style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                background: grounded ? 'var(--accent-mint)' : 'var(--accent-amber)',
              }} />
              <span style={{ fontWeight: 500, color: grounded ? 'var(--accent-mint)' : 'var(--accent-amber)' }}>
                {grounded ? 'Grounded in your document' : 'Not found in your material'}
              </span>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-1)' }}>
              {sources.map((source, i) => (
                <button
                  key={i}
                  onClick={() => onNavigateToPage(source.page)}
                  className="citation-chip"
                  style={{
                    padding: '2px 8px',
                    background: 'var(--bg-base)',
                    border: '1px solid var(--glass-border)',
                    borderRadius: 'var(--radius-full)',
                    fontSize: '0.75rem',
                    color: 'var(--accent-cyan)',
                    cursor: 'pointer',
                    transition: reducedMotion ? 'none' : 'all var(--transition-fast)',
                  }}
                  onMouseOver={(e) => e.target.style.background = 'var(--accent-cyan-dim)'}
                  onMouseOut={(e) => e.target.style.background = 'var(--bg-base)'}
                >
                  p. {source.page}
                </button>
              ))}
            </div>
            {!grounded && (
              <p style={{ marginTop: 'var(--space-2)', color: 'var(--accent-amber)', fontStyle: 'italic' }}>
                This answer is general knowledge.
              </p>
            )}
          </div>
        )}

        {/* Messages */}
        {renderMessages()}

        {/* Streaming Response */}
        {isStreaming && (
          <div className="message assistant streaming" style={{
            display: 'flex',
            gap: 'var(--space-3)',
            animation: reducedMotion ? 'none' : 'fadeIn var(--transition-normal)',
          }}>
            <div className="avatar" style={{
              width: '28px',
              height: '28px',
              borderRadius: '50%',
              background: 'linear-gradient(135deg, var(--accent-cyan), var(--accent-violet))',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '0.75rem',
              flexShrink: 0,
            }}>
              🤖
            </div>
            <div className="message-content" style={{ flex: 1, minWidth: 0 }}>
              <div className="message-text" style={{
                lineHeight: 1.6,
                whiteSpace: 'pre-wrap',
              }}>
                {streamedContent}
                <span className="cursor" style={{
                  display: 'inline-block',
                  width: '2px',
                  height: '1.2em',
                  background: 'var(--accent-cyan)',
                  animation: reducedMotion ? 'none' : 'pulse 1s infinite',
                  marginLeft: '2px',
                  verticalAlign: 'text-bottom',
                }} />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="tutor-input" style={{
        padding: 'var(--space-4)',
        borderTop: '1px solid var(--glass-border)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-3)',
      }}>
        <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
          <textarea
            ref={inputRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={selection ? "Ask a follow-up question..." : "Select text or type a question..."}
            disabled={isStreaming}
            className="textarea input"
            style={{ flex: 1, minHeight: '60px' }}
          />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
            <button
              onClick={handleSend}
              disabled={isStreaming || (!inputValue.trim() && !selection?.text)}
              className="btn btn-primary"
              style={{ padding: 'var(--space-2) var(--space-4)' }}
            >
              {isStreaming ? 'Streaming...' : 'Send'}
            </button>
            {isStreaming && (
              <button
                onClick={handleStop}
                className="btn btn-secondary"
                style={{ padding: 'var(--space-2) var(--space-4)' }}
              >
                Stop
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Conversation History Sidebar */}
      <ConversationHistory
        conversations={conversations}
        activeId={activeConversationId}
        onSelect={handleConversationSelect}
        onDelete={handleDeleteConversation}
        onNew={handleNewConversation}
      />
    </div>
  );
});

export const TutorPanel = forwardRef(TutorPanelInner);

function startDrag(e) {
  e.preventDefault();
  const startX = e.clientX;
  const startWidth = e.target.parentElement.offsetWidth;

  const handleMove = (e) => {
    const deltaX = startX - e.clientX;
    const newWidth = Math.max(320, Math.min(600, startWidth + deltaX));
    // This would need to be connected to the parent's divider handler
  };

  const handleUp = () => {
    document.removeEventListener('mousemove', handleMove);
    document.removeEventListener('mouseup', handleUp);
  };

  document.addEventListener('mousemove', handleMove);
  document.addEventListener('mouseup', handleUp);
}