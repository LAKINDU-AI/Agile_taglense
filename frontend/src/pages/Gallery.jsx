import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'

const MAX_FILES = 20

export default function Gallery({ user, onLogout }) {
  const navigate = useNavigate()
  const fileInput = useRef(null)
  const [images, setImages] = useState(null)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [open, setOpen] = useState(null)

  useEffect(() => {
    api.images().then((b) => setImages(b.images)).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    if (!open) return
    const close = (e) => e.key === 'Escape' && setOpen(null)
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [open])

  async function upload(fileList) {
    const files = Array.from(fileList)
    if (!files.length) return
    setError('')
    setResult(null)
    if (files.length > MAX_FILES) {
      setError(`You can upload up to ${MAX_FILES} images at once`)
      return
    }
    setUploading(true)
    try {
      const body = await api.upload(files)
      setResult(body)
      setImages((prev) => [...body.uploaded.slice().reverse(), ...(prev || [])])
    } catch (err) {
      if (err.body?.failed) setResult(err.body)
      else setError(err.message)
    } finally {
      setUploading(false)
      fileInput.current.value = ''
    }
  }

  async function logout() {
    await api.logout().catch(() => {})
    onLogout()
    navigate('/login', { replace: true })
  }

  const chooseFiles = () => fileInput.current.click()

  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">TagLens</span>
        <span className="muted email">{user.email}</span>
        <button className="secondary" onClick={logout}>Log out</button>
      </header>

      <main className="content">
        <div className="toolbar">
          <h2>My photos {images && <span className="muted">({images.length})</span>}</h2>
          <button onClick={chooseFiles} disabled={uploading}>{uploading ? 'Uploading…' : 'Upload images'}</button>
          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            hidden
            onChange={(e) => upload(e.target.files)}
          />
        </div>

        {error && <p className="error" role="alert">{error}</p>}
        {result && <UploadSummary result={result} onClose={() => setResult(null)} />}

        {images === null && !error && <p className="muted">Loading…</p>}
        {images && images.length === 0 && (
          <div className="empty">
            <p>No photos yet.</p>
            <p className="muted">Upload JPG, PNG or WebP images up to 10 MB each.</p>
            <button onClick={chooseFiles}>Upload images</button>
          </div>
        )}
        {images && images.length > 0 && (
          <ul className="grid">
            {images.map((img) => (
              <li key={img.id}>
                <button className="thumb" onClick={() => setOpen(img)} title={img.name}>
                  <img src={img.thumbUrl} alt={img.name} loading="lazy" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </main>

      {open && (
        <div className="lightbox" role="dialog" aria-label={open.name} onClick={() => setOpen(null)}>
          <img src={open.url} alt={open.name} onClick={(e) => e.stopPropagation()} />
          <p className="caption">{open.name} · {open.width}×{open.height}</p>
          <button className="close" onClick={() => setOpen(null)} aria-label="Close">×</button>
        </div>
      )}
    </div>
  )
}

function UploadSummary({ result, onClose }) {
  const ok = result.uploaded?.length || 0
  const failed = result.failed || []
  return (
    <div className={`notice ${failed.length ? 'warn' : 'ok'}`} role="status">
      <div>
        <strong>{ok} uploaded{failed.length ? `, ${failed.length} failed` : ''}</strong>
        {failed.length > 0 && (
          <ul>
            {failed.map((f, i) => <li key={i}>{f.name}: {f.error}</li>)}
          </ul>
        )}
      </div>
      <button className="link" onClick={onClose} aria-label="Dismiss">Dismiss</button>
    </div>
  )
}
