import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'

// TS-12: choose a new password using the link that was sent.
export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    if (password !== confirm) {
      setError('The two passwords don\'t match')
      return
    }
    setBusy(true)
    try {
      await api.confirmReset(token, password)
      setDone(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  if (done) {
    return (
      <main className="auth">
        <h1 className="brand">TagLens</h1>
        <div className="card">
          <h2>Password changed</h2>
          <p role="status">You can now log in with your new password.</p>
          <Link to="/login">Go to log in</Link>
        </div>
      </main>
    )
  }

  return (
    <main className="auth">
      <h1 className="brand">TagLens</h1>
      <form className="card" onSubmit={submit} noValidate>
        <h2>Choose a new password</h2>
        {!token && <p className="error" role="alert">This link is missing its code. <Link to="/forgot-password">Ask for a new one</Link>.</p>}
        <label>
          New password
          <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <label>
          Repeat new password
          <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required />
        </label>
        <p className="hint">At least 8 characters.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" disabled={busy || !token}>{busy ? 'Please wait…' : 'Change password'}</button>
        <p className="muted"><Link to="/forgot-password">Need a new link?</Link></p>
      </form>
    </main>
  )
}
