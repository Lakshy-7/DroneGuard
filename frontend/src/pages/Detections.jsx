import { useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Checkbox, FormControlLabel, Grid2 as Grid, Stack, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { DataTable, label, Pager, PageHeader, Panel, Select, SimChip, when } from '../components/common'

const MODULES = ['person', 'weapon', 'face', 'crowd']
const SIZE = 15

export default function Detections() {
  const status = useFetch('/ai/status')
  const cameras = useFetch('/cameras')
  const [type, setType] = useState('')
  const [page, setPage] = useState(0)
  const list = useFetch('/detections', { params: { detection_type: type || undefined, limit: SIZE, offset: page * SIZE }, topics: ['detections'] })
  const [modules, setModules] = useState(MODULES)
  const [camera, setCamera] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [webcam, setWebcam] = useState(false)
  const [scenario, setScenario] = useState('weapon')
  const video = useRef(null)
  const state = useRef({})
  state.current = { modules, camera }

  const analyze = async (blob) => {
    const form = new FormData()
    form.append('file', blob, 'frame.jpg')
    form.append('modules', state.current.modules.join(','))
    if (state.current.camera) form.append('camera_id', state.current.camera)
    setBusy(true)
    const data = await act(api.post('/ai/analyze', form))
    setBusy(false)
    if (data) setResult(data)
    return data
  }

  // Browser webcam: send one frame at a time and wait for the answer before the next.
  useEffect(() => {
    if (!webcam) return undefined
    let stopped = false
    let stream
    ;(async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640 } })
      } catch {
        setWebcam(false)
        return act(Promise.reject(new Error('Webcam unavailable or permission denied (needs localhost or HTTPS)')))
      }
      if (stopped) return stream.getTracks().forEach((t) => t.stop())
      video.current.srcObject = stream
      await video.current.play().catch(() => {})
      const canvas = document.createElement('canvas')
      while (!stopped) {
        await new Promise((r) => setTimeout(r, 1500))
        if (stopped || !video.current?.videoWidth) continue
        canvas.width = video.current.videoWidth
        canvas.height = video.current.videoHeight
        canvas.getContext('2d').drawImage(video.current, 0, 0)
        const blob = await new Promise((r) => canvas.toBlob(r, 'image/jpeg', 0.8))
        if (!(await analyze(blob))) break
      }
    })()
    return () => { stopped = true; stream?.getTracks().forEach((t) => t.stop()) }
  }, [webcam]) // eslint-disable-line

  const demo = () => act(api.post('/demo/scenario', { scenario, camera_id: camera ? Number(camera) : null }), 'Simulated scenario created')

  return (
    <>
      <PageHeader title="AI Detection Monitoring" />
      <Grid container spacing={2}>
        <Grid size={{ xs: 12, md: 4 }}>
          <Panel title="Model status">
            {status.data && Object.entries(status.data).map(([name, s]) => (
              <Alert key={name} severity={s.available ? 'success' : 'warning'} sx={{ mb: 1 }}>
                <b>{name}</b>: {s.message}{name === 'face' && !s.enabled ? ' — disabled in Settings' : ''}
              </Alert>
            ))}
          </Panel>
        </Grid>
        <Grid size={{ xs: 12, md: 8 }}>
          <Panel title="Analyse an image or your webcam">
            <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1} alignItems="center">
              {MODULES.map((m) => (
                <FormControlLabel key={m} label={m} control={<Checkbox checked={modules.includes(m)}
                  onChange={(e) => setModules(e.target.checked ? [...modules, m] : modules.filter((x) => x !== m))} />} />
              ))}
              <Select label="Attribute to camera" value={camera} onChange={setCamera} all="None"
                options={(cameras.data || []).map((c) => [c.id, c.name])} />
              <Button variant="contained" component="label" disabled={busy}>
                Upload image
                <input hidden type="file" accept="image/jpeg,image/png" onChange={(e) => { const f = e.target.files[0]; e.target.value = ''; if (f) analyze(f) }} />
              </Button>
              <Button variant="outlined" onClick={() => setWebcam(!webcam)}>{webcam ? 'Stop webcam' : 'Start webcam'}</Button>
            </Stack>
            <Box component="video" ref={video} muted playsInline sx={{ display: webcam ? 'block' : 'none', width: 240, mt: 1 }} />
            {result && (
              <Box mt={2}>
                <Box component="img" src={result.annotated_image} alt="analysis result" sx={{ maxWidth: '100%', maxHeight: 420 }} />
                <Typography variant="body2">
                  {result.detections.length} detection(s) in {result.inference_ms} ms (measured); {result.alerts.length} alert(s) raised.
                </Typography>
                {Object.entries(result.errors).map(([k, v]) => <Alert key={k} severity="info" sx={{ mt: 1 }}>{k}: {v}</Alert>)}
              </Box>
            )}
          </Panel>
        </Grid>
        <Grid size={12}>
          <Panel title="Demonstration mode (no model involved)">
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
              <Select label="Scenario" value={scenario} onChange={setScenario} options={['weapon', 'face_match', 'crowd', 'intrusion']} />
              <Button color="secondary" variant="outlined" onClick={demo}>Create SIMULATED alert</Button>
              <Typography variant="body2" color="text.secondary">Records are labelled SIMULATED everywhere.</Typography>
            </Stack>
          </Panel>
        </Grid>
        <Grid size={12}>
          <Panel title="Detection records" action={<Select label="Type" value={type} all="All types"
            onChange={(v) => { setType(v); setPage(0) }} options={['person', 'weapon', 'face', 'face_match', 'crowd']} />}>
            <DataTable rows={list.data?.items || []} columns={[
              { label: 'ID', key: 'id' }, { label: 'Type', render: (d) => label(d.detection_type) }, { label: 'Label', key: 'label' },
              { label: 'Confidence', render: (d) => d.confidence.toFixed(2) }, { label: 'Track', render: (d) => d.track_id ?? '—' },
              { label: 'Box', render: (d) => (d.bounding_box ? d.bounding_box.map(Math.round).join(', ') : '—') },
              { label: 'Source', render: (d) => (d.is_simulated ? <SimChip /> : cameras.data?.find((c) => c.id === d.camera_id)?.name || 'upload') },
              { label: 'Time', render: (d) => when(d.created_at) }]} />
            <Pager total={list.data?.total || 0} page={page} setPage={setPage} size={SIZE} />
          </Panel>
        </Grid>
      </Grid>
    </>
  )
}
