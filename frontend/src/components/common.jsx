import { useState } from 'react'
import {
  Alert, Box, Button, Chip, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel,
  MenuItem, Paper, Snackbar, Stack, Switch, Table, TableBody, TableCell, TableContainer, TableHead, TablePagination,
  TableRow, TextField, Typography,
} from '@mui/material'
import { SEVERITY } from '../theme'
import { useToast } from '../store/toast'

export const when = (iso) => (iso ? new Date(iso).toLocaleString() : '—')
export const label = (v) => String(v ?? '').replaceAll('_', ' ')

export function Toaster() {
  const { message, close } = useToast()
  return (
    <Snackbar key={message?.id} open={!!message} autoHideDuration={5000} onClose={close}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}>
      <Alert severity={message?.severity || 'info'} variant="filled" onClose={close}>{message?.text}</Alert>
    </Snackbar>
  )
}

export function PageHeader({ title, children }) {
  return (
    <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }}
      spacing={1} mb={2}>
      <Typography variant="h5">{title}</Typography>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>{children}</Stack>
    </Stack>
  )
}

export function Panel({ title, action, children, sx }) {
  return (
    <Paper sx={{ p: 2, height: '100%', ...sx }}>
      {title && (
        <Stack direction="row" justifyContent="space-between" alignItems="center" mb={1.5}>
          <Typography fontWeight={700}>{title}</Typography>
          {action}
        </Stack>
      )}
      {children}
    </Paper>
  )
}

export function Loadable({ state, children }) {
  if (state.error) return <Alert severity="error" action={<Button onClick={state.reload}>Retry</Button>}>{state.error}</Alert>
  if (!state.data) return <Box textAlign="center" p={4}><CircularProgress /></Box>
  return children
}

export const SeverityChip = ({ value }) => (
  <Chip size="small" label={value} sx={{ bgcolor: SEVERITY[value], color: '#0a1326', fontWeight: 700 }} />
)
const STATUS_COLOR = { online: 'success', offline: 'error', error: 'error', connecting: 'warning', NEW: 'warning',
  OPEN: 'warning', INVESTIGATING: 'info', RESOLVED: 'success' }
export const StatusChip = ({ value }) => (
  <Chip size="small" variant="outlined" color={STATUS_COLOR[value] || 'default'} label={label(value)} />
)
export const SimChip = () => <Chip size="small" label="SIMULATED" color="secondary" variant="outlined" />

/** columns: [{ label, key, render }] */
export function DataTable({ columns, rows, onRowClick, empty = 'Nothing to show yet.' }) {
  return (
    <TableContainer>
      <Table size="small">
        <TableHead>
          <TableRow>{columns.map((c) => <TableCell key={c.label} sx={{ color: 'primary.main' }}>{c.label}</TableCell>)}</TableRow>
        </TableHead>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.id} hover onClick={onRowClick && (() => onRowClick(r))}
              sx={onRowClick && { cursor: 'pointer' }}>
              {columns.map((c) => <TableCell key={c.label}>{c.render ? c.render(r) : r[c.key]}</TableCell>)}
            </TableRow>
          ))}
          {!rows.length && (
            <TableRow><TableCell colSpan={columns.length}><Typography color="text.secondary">{empty}</Typography></TableCell></TableRow>
          )}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

export const Pager = ({ total, page, setPage, size }) => (
  <TablePagination component="div" count={total} page={page} rowsPerPage={size} rowsPerPageOptions={[size]}
    onPageChange={(_, p) => setPage(p)} />
)

export function Select({ label: text, value, onChange, options, all, ...props }) {
  return (
    <TextField select size="small" label={text} value={value ?? ''} onChange={(e) => onChange(e.target.value)}
      sx={{ minWidth: 150 }} {...props}>
      {all && <MenuItem value="">{all}</MenuItem>}
      {options.map((o) => {
        const [v, t] = Array.isArray(o) ? o : [o, label(o)]
        return <MenuItem key={v} value={v}>{t}</MenuItem>
      })}
    </TextField>
  )
}

/** fields: [{ name, label, type, options, required, helper }]. onSubmit returns truthy to close. */
export function FormDialog({ title, fields, initial, onSubmit, onClose, submitText = 'Save' }) {
  const [values, setValues] = useState(initial)
  const [busy, setBusy] = useState(false)
  const set = (name, v) => setValues((s) => ({ ...s, [name]: v }))
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    const ok = await onSubmit(values)
    setBusy(false)
    if (ok) onClose()
  }
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <form onSubmit={submit}>
        <DialogTitle>{title}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} mt={1}>
            {fields.map((f) => {
              if (f.type === 'switch') {
                return <FormControlLabel key={f.name} label={f.label}
                  control={<Switch checked={!!values[f.name]} onChange={(e) => set(f.name, e.target.checked)} />} />
              }
              if (f.options) {
                return <Select key={f.name} label={f.label} value={values[f.name]} options={f.options}
                  onChange={(v) => set(f.name, v)} fullWidth />
              }
              return <TextField key={f.name} label={f.label} type={f.type || 'text'} size="small" required={f.required}
                multiline={f.type === 'textarea'} minRows={f.type === 'textarea' ? 3 : undefined}
                helperText={f.helper} value={values[f.name] ?? ''} onChange={(e) => set(f.name, e.target.value)}
                slotProps={{ inputLabel: f.type === 'datetime-local' ? { shrink: true } : {},
                  htmlInput: f.type === 'number' ? { step: 'any' } : {} }} />
            })}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={busy}>{submitText}</Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
