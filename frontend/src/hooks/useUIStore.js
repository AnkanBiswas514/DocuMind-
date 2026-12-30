import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const useUIStore = create(
  persist(
    (set, get) => ({
      // Reduced motion preference
      reducedMotion: false,
      toggleReducedMotion: () => set((state) => ({ reducedMotion: !state.reducedMotion })),

      // Split panel divider position (percentage for tutor panel)
      dividerPosition: 35, // 35% for tutor panel
      setDividerPosition: (position) => set({ dividerPosition: Math.max(20, Math.min(80, position)) }),

      // Active document for highlights panel
      activeHighlightColor: null,
      setActiveHighlightColor: (color) => set({ activeHighlightColor: color }),

      // Search state
      searchQuery: '',
      setSearchQuery: (query) => set({ searchQuery: query }),

      // Toast notifications
      toasts: [],
      addToast: (toast) => set((state) => ({
        toasts: [...state.toasts, { id: Date.now(), ...toast }]
      })),
      removeToast: (id) => set((state) => ({
        toasts: state.toasts.filter(t => t.id !== id)
      })),

      // Loading states
      globalLoading: false,
      setGlobalLoading: (loading) => set({ globalLoading: loading }),
    }),
    {
      name: 'documind-ui',
      partialize: (state) => ({
        reducedMotion: state.reducedMotion,
        dividerPosition: state.dividerPosition,
      }),
    }
  )
);