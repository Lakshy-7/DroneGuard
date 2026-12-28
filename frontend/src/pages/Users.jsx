import { useState } from 'react'
import { Button } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { useAuth } from '../store/auth'
import { DataTable, FormDialog, PageHeader, Panel, when } from '../components/common'

const ROLES = ['ADMIN', 'OPERATOR', 'VIEWER']
const toLocal = (iso) => (iso ? new Date(new Date(iso) - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16) : '')

export default function Users() {
  const me = useAuth((s) => s.user)
  const users = useFetch('/users')
  const [dialog, setDialog] = useState(null)
  const editing = dialog?.id
  const fields = [
    ...(editing ? [] : [{ name: 'username', label: 'Username', required: true }]),
    { name: 'email', label: 'Email', type: 'email', required: true }, { name: 'full_name', label: 'Full name' },
    { name: 'role', label: 'Role', options: ROLES },
    { name: 'access_expires_at', label: 'Access expires (optional)', type: 'datetime-local' },
    editing ? { name: 'new_password', label: 'Reset password (optional)', type: 'password' }
      : { name: 'password', label: 'Temporary password', type: 'password', required: true, helper: '10+ characters with upper, lower and digit' },
    ...(editing ? [{ name: 'is_active', label: 'Active', type: 'switch' }, { name: 'reset_two_factor', label: 'Reset two-factor', type: 'switch' }] : []),
  ]
  const save = async (v) => {
    const body = { ...v, access_expires_at: v.access_expires_at ? new Date(v.access_expires_at).toISOString() : null }
    if (editing) {
      if (!body.new_password) delete body.new_password
      if (body.role === dialog.role) delete body.role
    }
    const ok = await act(editing ? api.put(`/users/${v.id}`, body) : api.post('/users', body), 'User saved')
    users.reload()
    return ok
  }
  const remove = async (u) => {
    if (window.confirm(`Delete user ${u.username}?`)) { await act(api.delete(`/users/${u.id}`), 'Deleted'); users.reload() }
  }
  return (
    <>
      <PageHeader title="User Management">
        <Button variant="contained" onClick={() => setDialog({ username: '', email: '', full_name: '', role: 'VIEWER', password: '', access_expires_at: '' })}>Add user</Button>
      </PageHeader>
      <Panel>
        <DataTable rows={users.data || []} empty={users.error || 'No users.'} columns={[
          { label: 'Username', key: 'username' }, { label: 'Name', key: 'full_name' }, { label: 'Email', key: 'email' }, { label: 'Role', key: 'role' },
          { label: 'Active', render: (u) => (u.is_active ? 'yes' : 'no') }, { label: '2FA', render: (u) => (u.totp_enabled ? 'on' : 'off') },
          { label: 'Expires', render: (u) => when(u.access_expires_at) },
          { label: 'Actions', render: (u) => (
            <>
              <Button size="small" onClick={() => setDialog({ ...u, new_password: '', reset_two_factor: false, access_expires_at: toLocal(u.access_expires_at) })}>Edit</Button>
              {u.id !== me.id && <Button size="small" color="error" onClick={() => remove(u)}>Delete</Button>}
            </>) }]} />
      </Panel>
      {dialog && <FormDialog title={editing ? `Edit ${dialog.username}` : 'Add user'} fields={fields} initial={dialog} onSubmit={save} onClose={() => setDialog(null)} />}
    </>
  )
}
