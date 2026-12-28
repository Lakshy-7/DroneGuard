import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Box, Button, Grid2 as Grid, Stack, TextField, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act, download } from '../services/api'
import { useRole } from '../store/auth'
import { DataTable, FormDialog, label, Loadable, PageHeader, Panel, Select, SeverityChip, SimChip, StatusChip, when } from '../components/common'
import { SEVERITIES, STATUSES } from './Incidents'

export default function IncidentDetail() {
  const { id } = useParams()
  const go = useNavigate()
  const { isStaff, isAdmin } = useRole()
  const state = useFetch(`/incidents/${id}`, { topics: ['incidents'] })
  const users = useFetch(isStaff ? '/users/assignable' : '/auth/config')
  const [note, setNote] = useState('')
  const [editing, setEditing] = useState(false)
  const [link, setLink] = useState({ alerts: '', detections: '' })
  const i = state.data
  const locked = !isStaff || i?.status === 'CLOSED'

  const run = async (promise, text) => {
    const ok = await act(promise, text)
    state.reload()
    return ok
  }
  const update = (body) => run(api.put(`/incidents/${id}`, body), 'Incident updated')
  const upload = (e) => {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    run(api.post(`/incidents/${id}/evidence`, form), 'Evidence attached')
  }
  const ids = (text) => text.split(/[ ,]+/).map(Number).filter((n) => n > 0)
  const remove = async () => {
    if (window.confirm('Delete this incident and its timeline?') && (await act(api.delete(`/incidents/${id}`), 'Deleted'))) go('/incidents')
  }

  return (
    <Loadable state={state}>
      {i && (
        <>
          <PageHeader title={`Incident #${i.id}: ${i.title}`}>
            <Button onClick={() => download(`/incidents/${id}/report.pdf`, `incident-${id}.pdf`)}>PDF report</Button>
            {!locked && <Button onClick={() => setEditing(true)}>Edit</Button>}
            {isAdmin && <Button color="error" onClick={remove}>Delete</Button>}
          </PageHeader>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 7 }}>
              <Stack spacing={2}>
                <Panel>
                  <Stack direction="row" spacing={1} mb={1}><SeverityChip value={i.severity} /><StatusChip value={i.status} />{i.is_demo && <SimChip />}</Stack>
                  <Typography whiteSpace="pre-wrap">{i.description || 'No description.'}</Typography>
                  <Stack direction="row" spacing={1} mt={2} flexWrap="wrap" useFlexGap>
                    {isStaff && <Select label="Status" value={i.status} options={STATUSES} onChange={(status) => update({ status })} />}
                    {isStaff && users.data && Array.isArray(users.data) && (
                      <Select label="Assigned to" value={i.assigned_to ?? ''} all="Unassigned" disabled={locked}
                        options={users.data.map((u) => [u.id, u.username])} onChange={(v) => update({ assigned_to: v === '' ? null : v })} />
                    )}
                    {!isStaff && <Typography variant="body2">Assigned to: {i.assigned_username || 'nobody'}</Typography>}
                  </Stack>
                </Panel>
                <Panel title="Linked alerts">
                  <DataTable rows={i.alerts} empty="No alerts linked." columns={[
                    { label: 'ID', key: 'id' }, { label: 'Severity', render: (a) => <SeverityChip value={a.severity} /> },
                    { label: 'Description', render: (a) => <>{a.is_simulated && <SimChip />} {a.description}</> }]} />
                </Panel>
                <Panel title="Linked detections">
                  <DataTable rows={i.detections} empty="No detections linked." columns={[
                    { label: 'ID', key: 'id' }, { label: 'Type', render: (d) => label(d.detection_type) }, { label: 'Label', key: 'label' },
                    { label: 'Confidence', render: (d) => d.confidence.toFixed(2) }]} />
                  {!locked && (
                    <Stack direction="row" spacing={1} mt={1} flexWrap="wrap" useFlexGap>
                      <TextField size="small" label="Alert IDs" value={link.alerts} onChange={(e) => setLink({ ...link, alerts: e.target.value })} />
                      <TextField size="small" label="Detection IDs" value={link.detections} onChange={(e) => setLink({ ...link, detections: e.target.value })} />
                      <Button variant="outlined" onClick={async () => {
                        if (await run(api.post(`/incidents/${id}/links`, { alert_ids: ids(link.alerts), detection_ids: ids(link.detections) }), 'Linked')) setLink({ alerts: '', detections: '' })
                      }}>Link</Button>
                    </Stack>
                  )}
                </Panel>
                <Panel title="Evidence" action={!locked && (
                  <Button component="label" variant="outlined">Attach image or video
                    <input hidden type="file" accept="image/jpeg,image/png,video/mp4,video/webm,video/x-msvideo" onChange={upload} />
                  </Button>)}>
                  <DataTable rows={i.evidence} empty="No evidence attached." columns={[
                    { label: 'File', key: 'original_name' }, { label: 'Type', key: 'content_type' },
                    { label: 'Size', render: (f) => `${(f.size_bytes / 1024).toFixed(1)} KB` },
                    { label: 'SHA-256', render: (f) => `${f.sha256.slice(0, 12)}…` },
                    { label: '', render: (f) => isStaff && <Button size="small" onClick={() => download(`/incidents/${id}/evidence/${f.id}`, f.original_name)}>Download</Button> }]} />
                </Panel>
              </Stack>
            </Grid>
            <Grid size={{ xs: 12, md: 5 }}>
              <Panel title="Timeline">
                {!locked && (
                  <Stack direction="row" spacing={1} mb={2}>
                    <TextField size="small" fullWidth multiline label="Investigator note" value={note} onChange={(e) => setNote(e.target.value)} />
                    <Button variant="contained" disabled={!note.trim()} onClick={async () => {
                      if (await run(api.post(`/incidents/${id}/notes`, { text: note }), 'Note added')) setNote('')
                    }}>Add</Button>
                  </Stack>
                )}
                {i.events.map((e) => (
                  <Box key={e.id} sx={{ borderLeft: '2px solid', borderColor: 'primary.main', pl: 1.5, pb: 1.5 }}>
                    <Typography variant="caption" color="text.secondary">{when(e.created_at)} · {e.username} · {label(e.event_type)}</Typography>
                    <Typography variant="body2" whiteSpace="pre-wrap">{e.description}</Typography>
                  </Box>
                ))}
              </Panel>
            </Grid>
          </Grid>
          {editing && <FormDialog title="Edit incident" initial={{ title: i.title, description: i.description, severity: i.severity }}
            fields={[{ name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' },
              { name: 'severity', label: 'Severity', options: SEVERITIES }]} onSubmit={update} onClose={() => setEditing(false)} />}
        </>
      )}
    </Loadable>
  )
}
