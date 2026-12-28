import { useState } from 'react'
import { Alert, Box, Button, Grid2 as Grid, Stack, TextField, Typography } from '@mui/material'
import { useDrones } from '../hooks/useFetch'
import useFetch from '../hooks/useFetch'
import api, { act } from '../services/api'
import { useRole } from '../store/auth'
import DroneCard from '../components/DroneCard'
import MapView from '../components/MapView'
import { FormDialog, Loadable, PageHeader, Panel } from '../components/common'

const BLANK = { drone_code: '', name: '', mode: 'simulated', connection_string: '', mavlink_id: 1, latitude: 32.57, longitude: 75.12 }
const FIELDS = [
  { name: 'drone_code', label: 'Drone ID', required: true }, { name: 'name', label: 'Name', required: true },
  { name: 'mode', label: 'Mode', options: [['simulated', 'Simulated'], ['mavlink', 'Real / SITL (MAVLink)']] },
  { name: 'connection_string', label: 'MAVLink connection', helper: 'e.g. udpin:127.0.0.1:14550 or COM5' },
  { name: 'mavlink_id', label: 'MAVLink system ID', type: 'number' },
  { name: 'latitude', label: 'Start latitude', type: 'number' }, { name: 'longitude', label: 'Start longitude', type: 'number' },
]

export default function Drones() {
  const { isAdmin, isStaff } = useRole()
  const drones = useDrones()
  const config = useFetch('/drones/config')
  const [selected, setSelected] = useState(null)
  const [dialog, setDialog] = useState(null)
  const [altitude, setAltitude] = useState(20)
  const [step, setStep] = useState(30)
  const drone = drones.data.find((d) => d.id === selected) || drones.data[0]
  const real = drone && drone.mode === 'mavlink'
  const mayCommand = isStaff && drone && drone.status !== 'offline' && (!real || (isAdmin && config.data?.real_commands_enabled))

  const send = async (command, params = {}) => {
    const body = { command, params }
    if (real) {
      const typed = window.prompt(`REAL AIRCRAFT COMMAND "${command}".\nConfirm the area is clear, then type the drone ID (${drone.drone_code}):`)
      if (!typed) return
      body.confirm = true
      body.confirmation_text = typed
    }
    const result = await act(api.post(`/drones/${drone.id}/commands`, body))
    if (result) act(Promise.resolve({ data: true }), result.message)
  }

  const save = async (v) => {
    const body = { ...v, mavlink_id: Number(v.mavlink_id), latitude: Number(v.latitude), longitude: Number(v.longitude) }
    const ok = await act(v.id ? api.put(`/drones/${v.id}`, body) : api.post('/drones', body), 'Drone saved')
    drones.reload()
    return ok
  }
  const connection = async (action) => { await act(api.post(`/drones/${drone.id}/${action}`)); drones.reload() }
  const remove = async () => {
    if (window.confirm(`Delete ${drone.name} and its telemetry?`)) { await act(api.delete(`/drones/${drone.id}`), 'Deleted'); drones.reload() }
  }
  const Cmd = ({ name, params, children, ...props }) => (
    <Button variant="outlined" disabled={!mayCommand} onClick={() => send(name, params)} {...props}>{children}</Button>
  )

  return (
    <>
      <PageHeader title="Drone Management">
        {isAdmin && <Button variant="contained" onClick={() => setDialog(BLANK)}>Register drone</Button>}
      </PageHeader>
      <Loadable state={{ ...drones, data: drones.error ? null : drones.data }}>
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 4 }}>
            <Stack spacing={1}>
              {drones.data.map((d) => <DroneCard key={d.id} drone={d} selected={d.id === drone?.id} onClick={() => setSelected(d.id)} />)}
              {!drones.data.length && <Alert severity="info">No drones registered.</Alert>}
            </Stack>
          </Grid>
          {drone && (
            <Grid size={{ xs: 12, md: 8 }}>
              <Stack spacing={2}>
                <Alert severity={real ? 'warning' : 'info'}>
                  {real ? (config.data?.real_commands_enabled
                    ? 'REAL AIRCRAFT. Each command needs an administrator and typed confirmation.'
                    : 'Real commands are disabled on the server (ENABLE_REAL_DRONE_COMMANDS=false). Telemetry only.')
                    : 'SIMULATED drone: telemetry and commands do not control any hardware.'}
                </Alert>
                <Panel title={`Flight control — ${drone.name}`}>
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
                    {isStaff && (drone.status === 'offline'
                      ? <Button variant="contained" onClick={() => connection('connect')}>Connect</Button>
                      : <Button onClick={() => connection('disconnect')}>Disconnect</Button>)}
                    <TextField size="small" type="number" label="Altitude m" value={altitude} onChange={(e) => setAltitude(Number(e.target.value))} sx={{ width: 110 }} />
                    <Cmd name="takeoff" params={{ altitude }} variant="contained">Take off</Cmd>
                    <Cmd name="land">Land</Cmd>
                    <Cmd name="return_home">Return home</Cmd>
                    <Cmd name="emergency_land" color="error" variant="contained">Emergency land</Cmd>
                  </Stack>
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center" mt={2}>
                    <TextField size="small" type="number" label="Step m" value={step} onChange={(e) => setStep(Number(e.target.value))} sx={{ width: 100 }} />
                    <Cmd name="move" params={{ north: step }}>North</Cmd><Cmd name="move" params={{ north: -step }}>South</Cmd>
                    <Cmd name="move" params={{ east: -step }}>West</Cmd><Cmd name="move" params={{ east: step }}>East</Cmd>
                    <Cmd name="move" params={{ up: 5 }}>Up 5 m</Cmd><Cmd name="move" params={{ up: -5 }}>Down 5 m</Cmd>
                    <Cmd name="stop">Hold</Cmd>
                  </Stack>
                  <Typography mt={2} variant="body2" color="text.secondary">Gimbal and payload (real vehicles need compatible hardware)</Typography>
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap mt={1}>
                    <Cmd name="gimbal" params={{ pitch: -90 }}>Camera down</Cmd>
                    <Cmd name="gimbal" params={{ pitch: 0 }}>Camera forward</Cmd>
                    <Cmd name="spotlight" params={{ on: !drone.spotlight }}>Spotlight {drone.spotlight ? 'off' : 'on'}</Cmd>
                    <Cmd name="siren" params={{ on: !drone.siren }}>Siren {drone.siren ? 'off' : 'on'}</Cmd>
                    {!real && <Cmd name="track" params={{ latitude: drone.latitude + 0.0005, longitude: drone.longitude + 0.0005 }}>Auto-track simulated target</Cmd>}
                  </Stack>
                  {drone.gimbal && <Box mt={1}><Typography variant="caption">Gimbal pitch {drone.gimbal.pitch}°, spotlight {drone.spotlight ? 'ON' : 'off'}, siren {drone.siren ? 'ON' : 'off'}</Typography></Box>}
                </Panel>
                <MapView drones={[drone]} follow={[drone.latitude, drone.longitude]} />
                {isAdmin && (
                  <Stack direction="row" spacing={1}>
                    <Button disabled={drone.status !== 'offline'} onClick={() => setDialog({ ...drone })}>Edit drone</Button>
                    <Button color="error" onClick={remove}>Delete drone</Button>
                  </Stack>
                )}
              </Stack>
            </Grid>
          )}
        </Grid>
      </Loadable>
      {dialog && <FormDialog title={dialog.id ? 'Edit drone' : 'Register drone'} fields={FIELDS} initial={dialog} onSubmit={save} onClose={() => setDialog(null)} />}
    </>
  )
}
