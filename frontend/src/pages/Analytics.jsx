import { useState } from 'react'
import { Button, FormControlLabel, Grid2 as Grid, Paper, Stack, Switch, TextField, Typography } from '@mui/material'
import useFetch from '../hooks/useFetch'
import { download } from '../services/api'
import { Bars, Donut, Trend } from '../components/Charts'
import { Loadable, PageHeader, Panel } from '../components/common'

const day = (offset) => new Date(Date.now() - offset * 86400000).toISOString().slice(0, 10)

export default function Analytics() {
  const [from, setFrom] = useState(day(29))
  const [to, setTo] = useState(day(0))
  const [simulated, setSimulated] = useState(true)
  const params = { date_from: `${from}T00:00:00`, date_to: `${to}T23:59:59`, include_simulated: simulated }
  const data = useFetch('/analytics', { params, topics: ['alerts', 'incidents'] })
  const d = data.data
  const chart = (title, node, width = 4) => <Grid size={{ xs: 12, md: 6, lg: width }}><Panel title={title}>{node}</Panel></Grid>
  return (
    <>
      <PageHeader title="Analytics & Reports">
        <Button variant="outlined" onClick={() => download('/analytics/report.pdf', 'analytics.pdf', params)}>Download PDF</Button>
        <Button variant="outlined" onClick={() => download('/analytics/report.csv', 'analytics.csv', params)}>Download CSV</Button>
      </PageHeader>
      <Stack direction="row" spacing={1} mb={2} flexWrap="wrap" useFlexGap>
        <TextField size="small" type="date" label="From (UTC)" value={from} onChange={(e) => setFrom(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        <TextField size="small" type="date" label="To (UTC)" value={to} onChange={(e) => setTo(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        <FormControlLabel label="Include sample/simulated records" control={<Switch checked={simulated} onChange={(e) => setSimulated(e.target.checked)} />} />
      </Stack>
      <Loadable state={data}>
        {d && (
          <Grid container spacing={2}>
            {[['Detections', d.totals.detections], ['Alerts', d.totals.alerts], ['Escalated', d.totals.escalated_alerts],
              ['False positives', d.totals.false_positives], ['Incidents', d.totals.incidents],
              ['Avg. resolution (h)', d.resolution.average_hours ?? '—']].map(([k, v]) => (
              <Grid key={k} size={{ xs: 6, md: 2 }}>
                <Paper sx={{ p: 2 }}><Typography variant="body2" color="text.secondary">{k}</Typography><Typography variant="h5" color="primary">{v}</Typography></Paper>
              </Grid>
            ))}
            {chart('Detection and alert trends', <Trend data={d.trends} />, 12)}
            {chart('Detection types', <Donut data={d.detection_types} />)}
            {chart('Alert severity', <Bars data={d.alert_severity} />)}
            {chart('Incident status', <Donut data={d.incident_status} />)}
            {chart('Camera activity (detections)', <Bars data={d.camera_activity} />)}
            {chart('Drone activity (airborne telemetry samples)', <Bars data={d.drone_activity} />)}
            {chart('Detection confidence distribution', <Bars data={d.confidence_distribution} />)}
            {chart('Incident resolution', <Donut data={[{ name: 'Resolved', value: d.resolution.resolved }, { name: 'Unresolved', value: d.resolution.unresolved }]} />)}
          </Grid>
        )}
      </Loadable>
    </>
  )
}
