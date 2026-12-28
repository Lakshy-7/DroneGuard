import { Alert, Button, Grid2 as Grid, Stack, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { useRole } from '../store/auth'
import CameraFeed from '../components/CameraFeed'
import { Loadable, PageHeader, Panel, StatusChip, when } from '../components/common'

export default function LiveCameras() {
  const { isStaff } = useRole()
  const cameras = useFetch('/cameras', { topics: ['cameras'], interval: 5000 })
  const toggle = async (camera) => {
    await act(api.post(`/cameras/${camera.id}/${camera.running ? 'stop' : 'start'}`))
    cameras.reload()
  }
  return (
    <>
      <PageHeader title="Live Camera Monitoring" />
      <Loadable state={cameras}>
        {cameras.data && !cameras.data.length && <Alert severity="info">No cameras are registered.</Alert>}
        <Grid container spacing={2}>
          {(cameras.data || []).map((c) => (
            <Grid key={c.id} size={{ xs: 12, md: 6, xl: 4 }}>
              <Panel title={c.name} action={<StatusChip value={c.status} />}>
                <CameraFeed camera={c} />
                <Stack direction="row" justifyContent="space-between" alignItems="center" mt={1}>
                  <Typography variant="caption" color="text.secondary">
                    {c.camera_type.toUpperCase()}{c.camera_type === 'file' ? ' (recorded)' : ''} · {c.location || 'no location'}
                    {c.resolution && ` · ${c.resolution}`}{c.ai_enabled ? ' · AI on' : ''}{c.last_seen && ` · seen ${when(c.last_seen)}`}
                  </Typography>
                  {isStaff && c.camera_type !== 'webrtc' && (
                    <Button size="small" variant="outlined" onClick={() => toggle(c)}>{c.running ? 'Stop' : 'Start'}</Button>
                  )}
                </Stack>
              </Panel>
            </Grid>
          ))}
        </Grid>
      </Loadable>
    </>
  )
}
