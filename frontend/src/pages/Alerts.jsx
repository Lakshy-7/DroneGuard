import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, Stack, TextField, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act, errorText } from '../services/api'
import { useRole } from '../store/auth'
import { toast } from '../store/toast'
import { DataTable, label, Pager, PageHeader, Panel, Select, SeverityChip, SimChip, StatusChip, when } from '../components/common'

const SIZE = 20
const TYPES = ['weapon', 'face_match', 'crowd', 'intrusion', 'loitering', 'rapid_movement', 'drone_battery']

export default function Alerts() {
  const { isStaff } = useRole()
  const go = useNavigate()
  const [filters, setFilters] = useState({ severity: '', status: '', alert_type: '', search: '', date_from: '', date_to: '' })
  const [page, setPage] = useState(0)
  const [picked, setPicked] = useState([])
  const [open, setOpen] = useState(null)
  const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
  if (params.date_to) params.date_to += 'T23:59:59'
  const list = useFetch('/alerts', { params: { ...params, limit: SIZE, offset: page * SIZE }, topics: ['alerts'] })
  const set = (k) => (v) => { setFilters({ ...filters, [k]: v }); setPage(0); setPicked([]) }

  const bulk = async (action) => {
    await act(api.post('/alerts/bulk', { ids: picked, action }), 'Alerts updated')
    setPicked([])
    list.reload()
  }
  const createIncident = async (ids, severity) => {
    const data = await act(api.post('/incidents', { title: `Incident from alert${ids.length > 1 ? 's' : ''} #${ids.join(', #')}`, severity, alert_ids: ids }), 'Incident created')
    if (data) go(`/incidents/${data.id}`)
  }

  return (
    <>
      <PageHeader title="Alert Management">
        {isStaff && picked.length > 0 && (
          <>
            <Button onClick={() => bulk('acknowledge')}>Acknowledge ({picked.length})</Button>
            <Button onClick={() => bulk('resolve')}>Resolve</Button>
            <Button onClick={() => bulk('false_positive')}>False positive</Button>
            <Button variant="contained" onClick={() => createIncident(picked, 'MEDIUM')}>Create incident</Button>
          </>
        )}
      </PageHeader>
      <Panel>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap mb={2}>
          <TextField size="small" label="Search" value={filters.search} onChange={(e) => set('search')(e.target.value)} />
          <Select label="Severity" value={filters.severity} onChange={set('severity')} all="All" options={['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']} />
          <Select label="Status" value={filters.status} onChange={set('status')} all="All" options={['NEW', 'ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE']} />
          <Select label="Type" value={filters.alert_type} onChange={set('alert_type')} all="All" options={TYPES} />
          {['date_from', 'date_to'].map((k) => (
            <TextField key={k} size="small" type="date" label={k === 'date_from' ? 'From' : 'To'} value={filters[k]}
              onChange={(e) => set(k)(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
          ))}
        </Stack>
        <DataTable rows={list.data?.items || []} onRowClick={setOpen} empty={list.error || 'No alerts match these filters.'} columns={[
          ...(isStaff ? [{ label: '', render: (a) => <Checkbox size="small" checked={picked.includes(a.id)} onClick={(e) => e.stopPropagation()}
            onChange={(e) => setPicked(e.target.checked ? [...picked, a.id] : picked.filter((i) => i !== a.id))} /> }] : []),
          { label: 'ID', key: 'id' }, { label: 'Severity', render: (a) => <SeverityChip value={a.severity} /> },
          { label: 'Type', render: (a) => label(a.alert_type) },
          { label: 'Description', render: (a) => <Stack direction="row" spacing={1}>{a.is_simulated && <SimChip />}<span>{a.description}</span></Stack> },
          { label: 'Source', key: 'source' }, { label: 'Confidence', render: (a) => a.confidence?.toFixed(2) ?? '—' },
          { label: 'Status', render: (a) => <StatusChip value={a.status} /> }, { label: 'Time', render: (a) => when(a.created_at) }]} />
        <Pager total={list.data?.total || 0} page={page} setPage={setPage} size={SIZE} />
      </Panel>
      {open && <AlertDialog alert={open} onClose={() => setOpen(null)} onChanged={list.reload} createIncident={createIncident} />}
    </>
  )
}

function AlertDialog({ alert, onClose, onChanged, createIncident }) {
  const { isStaff } = useRole()
  const [note, setNote] = useState('')
  const [image, setImage] = useState(null)
  const run = async (action) => {
    if (await act(api.post(`/alerts/${alert.id}/${action}`, { note }), 'Alert updated')) { onChanged(); onClose() }
  }
  const showEvidence = async () => {
    try {
      const { data } = await api.get(`/alerts/${alert.id}/evidence`, { responseType: 'blob' })
      setImage(URL.createObjectURL(data))
    } catch (e) { toast(errorText(e), 'error') }
  }
  const closed = ['RESOLVED', 'FALSE_POSITIVE'].includes(alert.status)
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Alert #{alert.id} <SeverityChip value={alert.severity} /> {alert.is_simulated && <SimChip />}</DialogTitle>
      <DialogContent>
        <Typography>{alert.description}</Typography>
        {[['Type', label(alert.alert_type)], ['Source', alert.source], ['Confidence', alert.confidence?.toFixed(2) ?? '—'],
          ['Status', alert.status], ['Auto-escalated', alert.auto_escalated ? 'yes' : 'no'], ['Occurrences', alert.occurrence_count],
          ['Raised', when(alert.created_at)], ['Camera ID', alert.camera_id ?? '—'], ['Drone ID', alert.drone_id ?? '—'],
          ['Incident', alert.incident_id ?? 'none'], ['Resolution note', alert.resolution_note || '—']].map(([k, v]) => (
          <Typography key={k} variant="body2" color="text.secondary">{k}: {v}</Typography>
        ))}
        {alert.evidence_id && !image && <Button onClick={showEvidence}>View evidence frame</Button>}
        {image && <Box component="img" src={image} alt="evidence" sx={{ width: '100%', mt: 1 }} />}
        {isStaff && !closed && <TextField fullWidth size="small" label="Resolution note" value={note} onChange={(e) => setNote(e.target.value)} sx={{ mt: 2 }} />}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap' }}>
        {isStaff && !closed && (
          <>
            {alert.status === 'NEW' && <Button onClick={() => run('acknowledge')}>Acknowledge</Button>}
            <Button onClick={() => run('resolve')}>Resolve</Button>
            <Button onClick={() => run('false_positive')}>False positive</Button>
          </>
        )}
        {isStaff && !alert.incident_id && <Button onClick={() => createIncident([alert.id], alert.severity)}>Create incident</Button>}
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}
