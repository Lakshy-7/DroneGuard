import { create } from 'zustand'

export const useToast = create((set) => ({
  message: null,
  show: (text, severity = 'success') => set({ message: { text, severity, id: Date.now() } }),
  close: () => set({ message: null }),
}))
export const toast = (text, severity) => useToast.getState().show(text, severity)
