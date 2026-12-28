import { createTheme } from '@mui/material/styles'

export const GOLD = '#e8b84a'
export const BLUE = '#4f9cf9'
export const SEVERITY = { LOW: '#4f9cf9', MEDIUM: '#e8c547', HIGH: '#f28c38', CRITICAL: '#ef4d5a' }

export default createTheme({
  palette: {
    mode: 'dark',
    primary: { main: GOLD, contrastText: '#0a1326' },
    secondary: { main: BLUE },
    background: { default: '#0a1326', paper: '#111e3a' },
    divider: '#243558',
  },
  typography: { fontFamily: 'Inter, "Segoe UI", system-ui, sans-serif', h5: { fontWeight: 700 } },
  shape: { borderRadius: 10 },
  components: {
    MuiPaper: { styleOverrides: { root: { backgroundImage: 'none', border: '1px solid #243558' } } },
    MuiButton: { styleOverrides: { root: { textTransform: 'none', fontWeight: 600 } } },
    MuiTableCell: { styleOverrides: { root: { borderColor: '#243558' } } },
  },
})
