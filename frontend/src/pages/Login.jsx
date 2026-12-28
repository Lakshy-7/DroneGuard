import { useState } from 'react'
import { Alert, Box, Button, Paper, Stack, TextField, Typography } from '@mui/material'
import Shield from '@mui/icons-material/Shield'
import api, { errorText } from '../services/api'
import useFetch from '../hooks/useFetch'
import { useAuth } from '../store/auth'

export default function Login() {
  const setSession = useAuth((s) => s.setSession)
  const config = useFetch('/auth/config')
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ username: '', password: '', email: '', code: '' })
  const [challenge, setChallenge] = useState(null)
  const [message, setMessage] = useState(null)
  const bind = (name) => ({ value: form[name], onChange: (e) => setForm({ ...form, [name]: e.target.value }) })

  const submit = async (e) => {
    e.preventDefault()
    setMessage(null)
    try {
      if (challenge) {
        const { data } = await api.post('/auth/login/2fa', { challenge_token: challenge, code: form.code })
        setSession(data)
      } else if (mode === 'register') {
        await api.post('/auth/register', { username: form.username, email: form.email, password: form.password })
        setMode('login')
        setMessage({ severity: 'success', text: 'Account created with read-only access. Sign in.' })
      } else {
        const { data } = await api.post('/auth/login', { username: form.username, password: form.password })
        if (data.two_factor_required) setChallenge(data.challenge_token)
        else setSession(data)
      }
    } catch (error) {
      setMessage({ severity: 'error', text: errorText(error) })
    }
  }

  return (
    <Box minHeight="100vh" display="flex" alignItems="center" justifyContent="center" p={2}
      sx={{ background: 'radial-gradient(circle at 30% 20%, #1b3260, #0a1326 65%)' }}>
      <Paper sx={{ p: 4, width: 380 }}>
        <form onSubmit={submit}>
          <Stack spacing={2}>
            <Box textAlign="center">
              <Shield color="primary" sx={{ fontSize: 48 }} />
              <Typography variant="h5">DroneGuard</Typography>
              <Typography color="text.secondary" variant="body2">Drone Surveillance &amp; Alert Management</Typography>
            </Box>
            {message && <Alert severity={message.severity}>{message.text}</Alert>}
            {challenge ? (
              <TextField autoFocus required label="Authenticator or recovery code" {...bind('code')} />
            ) : (
              <>
                <TextField required autoFocus label="Username" autoComplete="username" {...bind('username')} />
                {mode === 'register' && <TextField required type="email" label="Email" {...bind('email')} />}
                <TextField required type="password" label="Password" autoComplete="current-password" {...bind('password')} />
              </>
            )}
            <Button type="submit" variant="contained" size="large">
              {challenge ? 'Verify' : mode === 'register' ? 'Create account' : 'Sign in'}
            </Button>
            {challenge && <Button onClick={() => setChallenge(null)}>Back</Button>}
            {!challenge && config.data?.allow_registration && (
              <Button onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
                {mode === 'login' ? 'Register' : 'Back to sign in'}
              </Button>
            )}
          </Stack>
        </form>
      </Paper>
    </Box>
  )
}
