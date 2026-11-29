import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'

// TS-12: ask for a reset link.
export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setMessage('')
    setBusy(true)
    try {
      setMessage((await api.requestReset(email)).message)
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
        <h2>Reset your password</h2>
        <p className="muted">Enter your email and we'll send you a link to choose a new password.</p>
        <label>
          Email
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        {message && <p className="notice ok" role="status">{message}</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" disabled={busy}>{busy ? 'Please wait…' : 'Send reset link'}</button>
        <p className="muted"><Link to="/login">Back to log in</Link></p>
      </form>
    </main>
  )
}
