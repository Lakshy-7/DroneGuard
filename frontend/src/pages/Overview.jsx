import { useNavigate } from 'react-router-dom'
import { Box, Grid2 as Grid, Paper, Stack, Typography } from '@mui/material'
import useFetch, { useDrones } from '../hooks/useFetch'
import { DataTable, label, Loadable, PageHeader, Panel, SeverityChip, SimChip, StatusChip, when } from '../components/common'
import { Bars, Trend } from '../components/Charts'
import DroneCard from '../components/DroneCard'
import MapView from '../components/MapView'

const CARDS = [
  ['total_cameras', 'Total cameras', '/live'], ['active_cameras', 'Active cameras', '/live'],
  ['total_drones', 'Total drones', '/drones'], ['online_drones', 'Online drones', '/drones'],
  ['total_detections', 'Total detections', '/analytics'], ['active_alerts', 'Active alerts', '/alerts'],
  ['critical_alerts', 'Critical alerts', '/alerts'], ['open_incidents', 'Open incidents', '/incidents'],
]

export default function Overview() {
  const go = useNavigate()
  const summary = useFetch('/dashboard', { topics: ['alerts', 'detections', 'incidents', 'cameras'], interval: 15000 })
  const stats = useFetch('/analytics', { params: { days: 14 }, topics: ['alerts', 'incidents'] })
  const cameras = useFetch('/cameras', { topics: ['cameras'] })
  const drones = useDrones()
  const d = summary.data
  return (
    <>
      <PageHeader title="Operations Overview" />
      <Loadable state={summary}>
        {d && (
          <Grid container spacing={2}>
            {CARDS.map(([key, text, to]) => (
              <Grid key={key} size={{ xs: 6, md: 3 }}>
                <Paper sx={{ p: 2, cursor: 'pointer' }} onClick={() => go(to)}>
                  <Typography color="text.secondary" variant="body2">{text}</Typography>
                  <Typography variant="h4" color={key === 'critical_alerts' && d.counts[key] ? 'error' : 'primary'}>{d.counts[key]}</Typography>
                </Paper>
              </Grid>
            ))}
            <Grid size={{ xs: 12, lg: 8 }}>
              <Panel title="Recent alerts">
                <DataTable rows={d.recent_alerts} onRowClick={() => go('/alerts')} columns={[
                  { label: 'Severity', render: (a) => <SeverityChip value={a.severity} /> },
                  { label: 'Type', render: (a) => <Stack direction="row" spacing={1}><span>{label(a.alert_type)}</span>{a.is_simulated && <SimChip />}</Stack> },
                  { label: 'Source', key: 'source' }, { label: 'Status', render: (a) => <StatusChip value={a.status} /> },
                  { label: 'Time', render: (a) => when(a.created_at) }]} />
              </Panel>
            </Grid>
            <Grid size={{ xs: 12, lg: 4 }}>
              <Panel title="Severity distribution (14 days)"><Bars data={stats.data?.alert_severity} /></Panel>
            </Grid>
            <Grid size={{ xs: 12, lg: 8 }}>
              <Panel title="Detection history (includes sample/simulated records)"><Trend data={stats.data?.trends} /></Panel>
            </Grid>
            <Grid size={{ xs: 12, lg: 4 }}>
              <Panel title="Camera status">
                {(cameras.data || []).map((c) => (
                  <Stack key={c.id} direction="row" justifyContent="space-between" py={0.5} spacing={1}>
                    <Typography variant="body2" noWrap>{c.name}</Typography><StatusChip value={c.status} />
                  </Stack>
                ))}
              </Panel>
            </Grid>
            <Grid size={{ xs: 12, lg: 8 }}>
              <Panel title="Map"><MapView drones={drones.data} cameras={cameras.data || []} /></Panel>
            </Grid>
            <Grid size={{ xs: 12, lg: 4 }}>
              <Panel title="Drone telemetry">
                <Stack spacing={1} maxHeight={340} overflow="auto">{drones.data.map((x) => <DroneCard key={x.id} drone={x} />)}</Stack>
              </Panel>
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <Panel title="Recent incidents">
                <DataTable rows={d.recent_incidents} onRowClick={(i) => go(`/incidents/${i.id}`)} columns={[
                  { label: 'Title', key: 'title' }, { label: 'Severity', render: (i) => <SeverityChip value={i.severity} /> },
                  { label: 'Status', render: (i) => <StatusChip value={i.status} /> }]} />
              </Panel>
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <Panel title="System activity" action={<Typography variant="caption">Uptime {Math.floor(d.uptime_seconds / 60)} min</Typography>}>
                {d.activity.map((a) => (
                  <Box key={a.id} py={0.5}>
                    <Typography variant="body2">{a.username} — {label(a.action)} {a.resource_type}</Typography>
                    <Typography variant="caption" color="text.secondary">{when(a.timestamp)}</Typography>
                  </Box>
                ))}
              </Panel>
            </Grid>
          </Grid>
        )}
      </Loadable>
    </>
  )
}
