import { useState } from 'react'
import { Stack, TextField } from '@mui/material'
import useFetch from '../hooks/useFetch'
import { DataTable, label, Pager, PageHeader, Panel, when } from '../components/common'

const SIZE = 30

export default function AuditLogs() {
  const [filters, setFilters] = useState({ action: '', username: '' })
  const [page, setPage] = useState(0)
  const list = useFetch('/audit-logs', { params: { ...filters, limit: SIZE, offset: page * SIZE } })
  return (
    <>
      <PageHeader title="Audit Logs" />
      <Panel>
        <Stack direction="row" spacing={1} mb={2}>
          {['action', 'username'].map((k) => (
            <TextField key={k} size="small" label={`Filter by ${k}`} value={filters[k]} onChange={(e) => { setFilters({ ...filters, [k]: e.target.value }); setPage(0) }} />
          ))}
        </Stack>
        <DataTable rows={list.data?.items || []} empty={list.error || 'No entries.'} columns={[
          { label: 'Time', render: (a) => when(a.timestamp) }, { label: 'User', key: 'username' }, { label: 'Action', render: (a) => label(a.action) },
          { label: 'Resource', render: (a) => `${a.resource_type} ${a.resource_id}` }, { label: 'Detail', key: 'detail' }, { label: 'IP', key: 'ip_address' }]} />
        <Pager total={list.data?.total || 0} page={page} setPage={setPage} size={SIZE} />
      </Panel>
    </>
  )
}
