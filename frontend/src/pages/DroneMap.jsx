import { useState } from 'react'
import { Grid2 as Grid, Stack, Typography } from '@mui/material'
import useFetch, { useDrones } from '../hooks/useFetch'
import api, { act } from '../services/api'
import { useRole } from '../store/auth'
import MapView from '../components/MapView'
import DroneCard from '../components/DroneCard'
import { PageHeader } from '../components/common'

export default function DroneMap() {
  const { isStaff } = useRole()
  const drones = useDrones()
  const cameras = useFetch('/cameras', { topics: ['cameras'] })
  const [selected, setSelected] = useState(null)
  const drone = drones.data.find((d) => d.id === selected)
  const history = useFetch(selected ? `/drones/${selected}/telemetry` : '/drones/config', { params: selected ? { limit: 200 } : {}, interval: 5000 })
  const trail = selected && Array.isArray(history.data) ? history.data.map((r) => [r.latitude, r.longitude]) : []

  const goto = async ({ lat, lng }) => {
    if (!isStaff || !drone?.simulated) return
    const res = await act(api.post(`/drones/${drone.id}/commands`, { command: 'goto', params: { latitude: lat, longitude: lng } }))
    if (res) act(Promise.resolve({ data: true }), res.message)
  }

  return (
    <>
      <PageHeader title="Interactive Drone Map" />
      <Typography variant="body2" color="text.secondary" mb={1}>
        Select a drone to see its recorded trail. For an airborne simulated drone, click the map to fly there.
      </Typography>
      <Grid container spacing={2}>
        <Grid size={{ xs: 12, lg: 9 }}>
          <MapView height="70vh" drones={drones.data} cameras={cameras.data || []} trail={trail} onMapClick={goto} />
        </Grid>
        <Grid size={{ xs: 12, lg: 3 }}>
          <Stack spacing={1}>
            {drones.data.map((d) => <DroneCard key={d.id} drone={d} selected={d.id === selected} onClick={() => setSelected(d.id)} />)}
          </Stack>
        </Grid>
      </Grid>
    </>
  )
}
