import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Checkbox, Stack, TextField } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act, download } from '../services/api'
import { useRole } from '../store/auth'
import { DataTable, FormDialog, Pager, PageHeader, Panel, Select, SeverityChip, StatusChip, when } from '../components/common'

export const SEVERITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
export const STATUSES = ['OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED']
const SIZE = 20

export default function Incidents() {
  const { isStaff } = useRole()
  const go = useNavigate()
  const [filters, setFilters] = useState({ status: '', severity: '', search: '' })
  const [page, setPage] = useState(0)
  const [picked, setPicked] = useState([])
  const [creating, setCreating] = useState(false)
  const [target, setTarget] = useState('INVESTIGATING')
  const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
  const list = useFetch('/incidents', { params: { ...params, limit: SIZE, offset: page * SIZE }, topics: ['incidents'] })
  const set = (k) => (v) => { setFilters({ ...filters, [k]: v }); setPage(0); setPicked([]) }

  const create = async (v) => {
    const data = await act(api.post('/incidents', v), 'Incident created')
    if (data) go(`/incidents/${data.id}`)
    return data
  }
  const bulk = async () => {
    const data = await act(api.post('/incidents/bulk', { ids: picked, status: target }))
    if (data) act(Promise.resolve({ data: true }), `${data.updated} updated, ${data.skipped} not allowed`)
    setPicked([])
    list.reload()
  }

  return (
    <>
      <PageHeader title="Incident Management">
        <Button onClick={() => download('/incidents/export.csv', 'incidents.csv', params)}>Export CSV</Button>
        {isStaff && <Button variant="contained" onClick={() => setCreating(true)}>New incident</Button>}
      </PageHeader>
      <Panel>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap mb={2} alignItems="center">
          <TextField size="small" label="Search" value={filters.search} onChange={(e) => set('search')(e.target.value)} />
          <Select label="Status" value={filters.status} onChange={set('status')} all="All" options={STATUSES} />
          <Select label="Severity" value={filters.severity} onChange={set('severity')} all="All" options={SEVERITIES} />
          {isStaff && picked.length > 0 && (
            <>
              <Select label="Bulk status" value={target} onChange={setTarget} options={STATUSES} />
              <Button variant="outlined" onClick={bulk}>Apply to {picked.length}</Button>
            </>
          )}
        </Stack>
        <DataTable rows={list.data?.items || []} onRowClick={(i) => go(`/incidents/${i.id}`)} empty={list.error || 'No incidents.'} columns={[
          ...(isStaff ? [{ label: '', render: (i) => <Checkbox size="small" checked={picked.includes(i.id)} onClick={(e) => e.stopPropagation()}
            onChange={(e) => setPicked(e.target.checked ? [...picked, i.id] : picked.filter((x) => x !== i.id))} /> }] : []),
          { label: 'ID', key: 'id' }, { label: 'Title', key: 'title' }, { label: 'Severity', render: (i) => <SeverityChip value={i.severity} /> },
          { label: 'Status', render: (i) => <StatusChip value={i.status} /> }, { label: 'Created', render: (i) => when(i.created_at) },
          { label: 'Updated', render: (i) => when(i.updated_at) }]} />
        <Pager total={list.data?.total || 0} page={page} setPage={setPage} size={SIZE} />
      </Panel>
      {creating && <FormDialog title="New incident" submitText="Create" initial={{ title: '', description: '', severity: 'MEDIUM' }}
        fields={[{ name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' },
          { name: 'severity', label: 'Severity', options: SEVERITIES }]} onSubmit={create} onClose={() => setCreating(false)} />}
    </>
  )
}
