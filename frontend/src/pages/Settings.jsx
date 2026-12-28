import { useEffect, useState } from 'react'
import { Alert, Box, Button, FormControlLabel, Grid2 as Grid, Stack, Switch, TextField, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { useAuth, useRole } from '../store/auth'
import { DataTable, label, PageHeader, Panel, Select } from '../components/common'

export default function Settings() {
  const { isAdmin } = useRole()
  return (
    <>
      <PageHeader title="Settings & Security" />
      <Grid container spacing={2}>
        <Grid size={{ xs: 12, md: 6 }}><Password /></Grid>
        <Grid size={{ xs: 12, md: 6 }}><TwoFactor /></Grid>
        <Grid size={12}><SystemSettings /></Grid>
        {isAdmin && <Grid size={12}><Faces /></Grid>}
      </Grid>
    </>
  )
}

function Password() {
  const { user, setUser } = useAuth()
  const [form, setForm] = useState({ current_password: '', new_password: '' })
  const submit = async (e) => {
    e.preventDefault()
    if (await act(api.post('/auth/change-password', form), 'Password changed')) {
      setUser({ ...user, must_change_password: false })
      setForm({ current_password: '', new_password: '' })
    }
  }
  return (
    <Panel title="Change password">
      <form onSubmit={submit}>
        <Stack spacing={1.5}>
          {['current_password', 'new_password'].map((k) => (
            <TextField key={k} required size="small" type="password" label={label(k)} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          ))}
          <Button type="submit" variant="contained">Change password</Button>
        </Stack>
      </form>
    </Panel>
  )
}

function TwoFactor() {
  const { user, setUser } = useAuth()
  const [setup, setSetup] = useState(null)
  const [codes, setCodes] = useState(null)
  const [value, setValue] = useState('')
  const begin = async () => { setSetup(await act(api.post('/auth/2fa/setup'))); setValue('') }
  const enable = async () => {
    const data = await act(api.post('/auth/2fa/enable', { code: value }), 'Two-factor enabled')
    if (data) { setCodes(data.recovery_codes); setSetup(null); setUser({ ...user, totp_enabled: true }) }
  }
  const disable = async () => {
    if (await act(api.post('/auth/2fa/disable', { password: value }), 'Two-factor disabled')) { setUser({ ...user, totp_enabled: false }); setValue(''); setCodes(null) }
  }
  return (
    <Panel title="Two-factor authentication (TOTP)">
      <Stack spacing={1.5} alignItems="flex-start">
        {codes && <Alert severity="warning">Save these recovery codes now; they are shown once:<Box component="pre">{codes.join('\n')}</Box></Alert>}
        {user.totp_enabled ? (
          <>
            <Typography>Enabled.</Typography>
            <TextField size="small" type="password" label="Password to disable" value={value} onChange={(e) => setValue(e.target.value)} />
            <Button color="error" onClick={disable}>Disable</Button>
          </>
        ) : setup ? (
          <>
            <Box component="img" src={setup.qr_code} alt="TOTP QR code" sx={{ width: 180, bgcolor: '#fff' }} />
            <Typography variant="body2">Or enter this key: {setup.secret}</Typography>
            <TextField size="small" label="6-digit code" value={value} onChange={(e) => setValue(e.target.value)} />
            <Button variant="contained" onClick={enable}>Verify and enable</Button>
          </>
        ) : <Button variant="outlined" onClick={begin}>Set up two-factor</Button>}
      </Stack>
    </Panel>
  )
}

function SystemSettings() {
  const { isAdmin } = useRole()
  const data = useFetch('/settings')
  const [values, setValues] = useState({})
  useEffect(() => { if (data.data) setValues(Object.fromEntries(data.data.items.map((i) => [i.key, i.value]))) }, [data.data])
  const save = async () => {
    const changes = Object.fromEntries(data.data.items.filter((i) => values[i.key] !== i.value)
      .map((i) => [i.key, i.type === 'bool' ? values[i.key] : Number(values[i.key])]))
    await act(api.put('/settings', changes), 'Settings saved')
    data.reload()
  }
  return (
    <Panel title="Detection and alert settings" action={isAdmin && <Button variant="contained" onClick={save}>Save settings</Button>}>
      <Grid container spacing={2}>
        {(data.data?.items || []).map((i) => (
          <Grid key={i.key} size={{ xs: 12, sm: 6, lg: 4 }}>
            {i.type === 'bool' ? (
              <FormControlLabel label={i.description} control={<Switch disabled={!isAdmin} checked={!!values[i.key]} onChange={(e) => setValues({ ...values, [i.key]: e.target.checked })} />} />
            ) : (
              <TextField fullWidth size="small" type="number" disabled={!isAdmin} label={label(i.key)} helperText={`${i.description} (${i.min}–${i.max})`}
                value={values[i.key] ?? ''} onChange={(e) => setValues({ ...values, [i.key]: e.target.value })} slotProps={{ htmlInput: { step: 'any' } }} />
            )}
          </Grid>
        ))}
      </Grid>
      {data.data && (
        <Typography variant="body2" color="text.secondary" mt={2}>
          Integrations: {Object.entries(data.data.integrations).map(([k, v]) => `${label(k)}: ${label(String(v))}`).join(' · ')}
        </Typography>
      )}
    </Panel>
  )
}

function Faces() {
  const list = useFetch('/faces')
  const [form, setForm] = useState({ person_name: '', consent_reference: '', category: 'watchlist', consent_confirmed: false })
  const [file, setFile] = useState(null)
  const enroll = async () => {
    const body = new FormData()
    Object.entries(form).forEach(([k, v]) => body.append(k, v))
    body.append('file', file)
    if (await act(api.post('/faces', body), 'Face enrolled')) { setFile(null); setForm({ ...form, person_name: '', consent_reference: '', consent_confirmed: false }) }
    list.reload()
  }
  const run = async (promise) => { await act(promise, 'Updated'); list.reload() }
  return (
    <Panel title="Face enrollment (administrators only; consent required)">
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center" mb={2}>
        <TextField size="small" label="Person name" value={form.person_name} onChange={(e) => setForm({ ...form, person_name: e.target.value })} />
        <TextField size="small" label="Consent / authority reference" value={form.consent_reference} onChange={(e) => setForm({ ...form, consent_reference: e.target.value })} />
        <Select label="List" value={form.category} options={['watchlist', 'authorized']} onChange={(category) => setForm({ ...form, category })} />
        <Button component="label">{file ? file.name : 'Choose photo'}<input hidden type="file" accept="image/*" onChange={(e) => setFile(e.target.files[0])} /></Button>
        <FormControlLabel label="Consent or legal authority confirmed" control={<Switch checked={form.consent_confirmed} onChange={(e) => setForm({ ...form, consent_confirmed: e.target.checked })} />} />
        <Button variant="contained" disabled={!file || !form.person_name || !form.consent_reference || !form.consent_confirmed} onClick={enroll}>Enroll</Button>
      </Stack>
      <DataTable rows={list.data || []} empty="Nobody is enrolled." columns={[
        { label: 'Name', key: 'person_name' }, { label: 'List', key: 'category' }, { label: 'Consent ref', key: 'consent_reference' },
        { label: 'Active', render: (f) => (f.is_active ? 'yes' : 'no') },
        { label: 'Actions', render: (f) => (
          <>
            <Button size="small" onClick={() => run(api.post(`/faces/${f.id}/toggle`))}>{f.is_active ? 'Deactivate' : 'Activate'}</Button>
            <Button size="small" color="error" onClick={() => window.confirm('Delete this enrollment?') && run(api.delete(`/faces/${f.id}`))}>Delete</Button>
          </>) }]} />
    </Panel>
  )
}
