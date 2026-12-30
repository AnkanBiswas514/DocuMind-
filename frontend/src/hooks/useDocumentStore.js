import { create } from 'zustand';
import { api } from '../services/api';

export const useDocumentStore = create((set, get) => ({
  documents: [],
  currentDocument: null,
  pages: {},
  highlights: {},
  conversations: [],
  currentConversation: null,
  messages: [],
  loading: false,
  error: null,

  // Fetch all documents
  fetchDocuments: async () => {
    set({ loading: true, error: null });
    try {
      const response = await api.get('/documents');
      set({ documents: response.documents, loading: false });
    } catch (error) {
      set({ error: error.message, loading: false });
    }
  },

  // Upload documents with progress tracking
  uploadDocuments: async (files, onProgress) => {
    set({ loading: true, error: null });
    const formData = new FormData();
    files.forEach(file => formData.append('files', file));

    try {
      const response = await api.upload('/documents', formData, (progress) => {
        if (onProgress) onProgress(progress);
      });
      // Refresh documents list
      await get().fetchDocuments();
      return response.results;
    } catch (error) {
      set({ error: error.message, loading: false });
      throw error;
    }
  },

  // Delete document
  deleteDocument: async (id) => {
    try {
      await api.delete(`/documents/${id}`);
      set((state) => ({
        documents: state.documents.filter(d => d.id !== id),
        currentDocument: state.currentDocument?.id === id ? null : state.currentDocument,
      }));
    } catch (error) {
      set({ error: error.message });
      throw error;
    }
  },

  // Get document details
  fetchDocument: async (id) => {
    try {
      const doc = await api.get(`/documents/${id}`);
      set({ currentDocument: doc });
      return doc;
    } catch (error) {
      set({ error: error.message });
      throw error;
    }
  },

  // Get page text
  fetchPage: async (docId, pageNumber) => {
    const cacheKey = `${docId}:${pageNumber}`;
    if (get().pages[cacheKey]) {
      return get().pages[cacheKey];
    }

    try {
      const page = await api.get(`/documents/${docId}/pages/${pageNumber}`);
      set((state) => ({
        pages: { ...state.pages, [cacheKey]: page }
      }));
      return page;
    } catch (error) {
      console.error('Failed to fetch page:', error);
      return null;
    }
  },

  // Update reading progress
  updateProgress: async (docId, page) => {
    try {
      await api.put(`/documents/${docId}/progress`, { page });
      set((state) => ({
        currentDocument: state.currentDocument?.id === docId
          ? { ...state.currentDocument, last_read_page: page, last_opened_at: new Date().toISOString() }
          : state.currentDocument,
        documents: state.documents.map(d =>
          d.id === docId ? { ...d, last_read_page: page, last_opened_at: new Date().toISOString() } : d
        ),
      }));
    } catch (error) {
      console.error('Failed to update progress:', error);
    }
  },

  // Search within document
  searchDocument: async (docId, query) => {
    if (!query.trim()) return [];
    try {
      const response = await api.get(`/documents/${docId}/search`, { params: { q: query } });
      return response.hits;
    } catch (error) {
      console.error('Search failed:', error);
      return [];
    }
  },

  // Highlights
  fetchHighlights: async (docId) => {
    try {
      const highlights = await api.get(`/documents/${docId}/highlights`);
      set((state) => ({
        highlights: { ...state.highlights, [docId]: highlights }
      }));
      return highlights;
    } catch (error) {
      console.error('Failed to fetch highlights:', error);
      return [];
    }
  },

  createHighlight: async (docId, highlight) => {
    try {
      const newHighlight = await api.post(`/documents/${docId}/highlights`, highlight);
      set((state) => ({
        highlights: {
          ...state.highlights,
          [docId]: [...(state.highlights[docId] || []), newHighlight]
        }
      }));
      return newHighlight;
    } catch (error) {
      console.error('Failed to create highlight:', error);
      throw error;
    }
  },

  updateHighlight: async (highlightId, updates) => {
    try {
      const updated = await api.patch(`/highlights/${highlightId}`, updates);
      set((state) => {
        const newHighlights = { ...state.highlights };
        Object.keys(newHighlights).forEach(docId => {
          newHighlights[docId] = newHighlights[docId].map(h =>
            h.id === highlightId ? updated : h
          );
        });
        return { highlights: newHighlights };
      });
      return updated;
    } catch (error) {
      console.error('Failed to update highlight:', error);
      throw error;
    }
  },

  deleteHighlight: async (highlightId) => {
    try {
      await api.delete(`/highlights/${highlightId}`);
      set((state) => {
        const newHighlights = { ...state.highlights };
        Object.keys(newHighlights).forEach(docId => {
          newHighlights[docId] = newHighlights[docId].filter(h => h.id !== highlightId);
        });
        return { highlights: newHighlights };
      });
    } catch (error) {
      console.error('Failed to delete highlight:', error);
      throw error;
    }
  },

  // Conversations
  fetchConversations: async (docId) => {
    try {
      const conversations = await api.get('/conversations', { params: { document_id: docId } });
      set({ conversations });
      return conversations;
    } catch (error) {
      console.error('Failed to fetch conversations:', error);
      return [];
    }
  },

  fetchMessages: async (conversationId) => {
    try {
      const messages = await api.get(`/conversations/${conversationId}/messages`);
      set({ messages, currentConversation: conversationId });
      return messages;
    } catch (error) {
      console.error('Failed to fetch messages:', error);
      return [];
    }
  },

  deleteConversation: async (conversationId) => {
    try {
      await api.delete(`/conversations/${conversationId}`);
      set((state) => ({
        conversations: state.conversations.filter(c => c.id !== conversationId),
        currentConversation: state.currentConversation === conversationId ? null : state.currentConversation,
        messages: state.currentConversation === conversationId ? [] : state.messages,
      }));
    } catch (error) {
      console.error('Failed to delete conversation:', error);
      throw error;
    }
  },

  // Clear current document
  clearCurrentDocument: () => set({ currentDocument: null, pages: {}, highlights: {} }),
}));