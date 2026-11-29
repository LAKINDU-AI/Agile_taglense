import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'

const COPY = {
  login: { title: 'Log in', button: 'Log in', switchText: 'New to TagLens?', switchLink: 'Create an account', switchTo: '/register' },
  register: { title: 'Create your account', button: 'Sign up', switchText: 'Already have an account?', switchLink: 'Log in', switchTo: '/login' },
}

export default function AuthForm({ mode, onAuth }) {
  const copy = COPY[mode]
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const { user } = await (mode === 'login' ? api.login(email, password) : api.register(email, password))
      onAuth(user)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth">
      <h1 className="brand">TagLens</h1>
      <form className="card" onSubmit={submit} noValidate>
        <h2>{copy.title}</h2>
        <label>
          Email
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {mode === 'register' && <p className="hint">At least 8 characters.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {mode === 'login' && <p className="muted"><Link to="/forgot-password">Forgot your password?</Link></p>}
        <button type="submit" disabled={busy}>{busy ? 'Please wait…' : copy.button}</button>
        <p className="muted">
          {copy.switchText} <Link to={copy.switchTo}>{copy.switchLink}</Link>
        </p>
      </form>
    </main>
  )
}
