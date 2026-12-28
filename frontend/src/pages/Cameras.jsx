import { useState } from 'react'
import { Button, Stack } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { DataTable, FormDialog, PageHeader, Panel, StatusChip, when } from '../components/common'

const BLANK = { name: '', camera_type: 'webcam', source: '0', location: '', location_lat: '', location_lng: '',
  ai_enabled: false, restricted_zone: false, viewer_allowed: true }

export default function Cameras() {
  const cameras = useFetch('/cameras', { topics: ['cameras'] })
  const videos = useFetch('/cameras/videos')
  const [dialog, setDialog] = useState(null)

  const fields = [
    { name: 'name', label: 'Name', required: true },
    { name: 'camera_type', label: 'Type', options: [['webcam', 'Webcam (on the server PC)'], ['rtsp', 'RTSP'], ['http', 'HTTP / MJPEG'],
      ['file', 'Video file'], ['webrtc', 'WebRTC (WHEP)'], ['drone', 'Drone video feed']] },
    { name: 'source', label: 'Source', helper: `Device index, stream URL, or video file name (${(videos.data || []).join(', ') || 'none uploaded'}). When editing, leave blank to keep the saved value.` },
    { name: 'location', label: 'Location' }, { name: 'location_lat', label: 'Latitude', type: 'number' },
    { name: 'location_lng', label: 'Longitude', type: 'number' }, { name: 'ai_enabled', label: 'Run AI detection on this camera', type: 'switch' },
    { name: 'restricted_zone', label: 'Restricted zone (any person raises an alert)', type: 'switch' },
    { name: 'viewer_allowed', label: 'Visible to viewers', type: 'switch' },
  ]

  const save = async (v) => {
    const number = (x) => (x === '' || x == null ? null : Number(x))
    const body = { ...v, source: v.id && !v.source ? null : v.source, location_lat: number(v.location_lat), location_lng: number(v.location_lng) }
    const ok = await act(v.id ? api.put(`/cameras/${v.id}`, body) : api.post('/cameras', body), 'Camera saved')
    cameras.reload()
    return ok
  }
  const remove = async (c) => {
    if (window.confirm(`Delete camera "${c.name}"?`)) { await act(api.delete(`/cameras/${c.id}`), 'Deleted'); cameras.reload() }
  }
  const upload = async (e) => {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    await act(api.post('/cameras/videos', form), `Uploaded ${file.name}. Add a camera of type "Video file".`)
    videos.reload()
  }
  const toggle = async (c) => { await act(api.post(`/cameras/${c.id}/${c.running ? 'stop' : 'start'}`)); cameras.reload() }

  return (
    <>
      <PageHeader title="Camera Management">
        <Button component="label">Upload video<input hidden type="file" accept="video/*" onChange={upload} /></Button>
        <Button variant="contained" onClick={() => setDialog(BLANK)}>Add camera</Button>
      </PageHeader>
      <Panel>
        <DataTable rows={cameras.data || []} empty={cameras.error || 'No cameras yet.'} columns={[
          { label: 'Name', key: 'name' }, { label: 'Type', key: 'camera_type' }, { label: 'Source', key: 'source_masked' },
          { label: 'Location', key: 'location' }, { label: 'Health', render: (c) => <><StatusChip value={c.status} /> {c.status_message}</> },
          { label: 'Last seen', render: (c) => when(c.last_seen) }, { label: 'AI', render: (c) => (c.ai_enabled ? 'on' : 'off') },
          { label: 'Actions', render: (c) => (
            <Stack direction="row">
              {c.camera_type !== 'webrtc' && <Button size="small" onClick={() => toggle(c)}>{c.running ? 'Stop' : 'Start'}</Button>}
              <Button size="small" onClick={() => setDialog({ ...c, source: '', location_lat: c.location_lat ?? '', location_lng: c.location_lng ?? '' })}>Edit</Button>
              <Button size="small" color="error" onClick={() => remove(c)}>Delete</Button>
            </Stack>) }]} />
      </Panel>
      {dialog && <FormDialog title={dialog.id ? 'Edit camera' : 'Add camera'} fields={fields} initial={dialog} onSubmit={save} onClose={() => setDialog(null)} />}
    </>
  )
}
