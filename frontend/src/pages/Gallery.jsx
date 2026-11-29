import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import DeleteImage from '../components/DeleteImage.jsx'
import TagPanel from '../components/TagPanel.jsx'

const MAX_FILES = 20
const MAX_SUGGESTIONS = 14
const clean = (s) => s.trim().replace(/\s+/g, ' ').toLowerCase()

export default function Gallery({ user, onLogout }) {
  const navigate = useNavigate()
  const fileInput = useRef(null)
  const [images, setImages] = useState(null)
  const [filter, setFilter] = useState([]) // tags the gallery is narrowed to (an image needs all of them)
  const [search, setSearch] = useState('')
  const [allTags, setAllTags] = useState([])
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [open, setOpen] = useState(null)

  const load = useCallback(async () => {
    try {
      const [imgs, tags] = await Promise.all([api.images(filter), api.myTags()])
      setImages(imgs.images)
      setAllTags(tags.tags)
    } catch (e) {
      setError(e.message)
    }
  }, [filter])

  useEffect(() => { load() }, [load])

  // While the AI is still tagging something, check again every couple of seconds.
  const anyProcessing = images?.some((i) => i.tagStatus === 'processing')
  useEffect(() => {
    if (!anyProcessing) return
    const timer = setTimeout(load, 2000)
    return () => clearTimeout(timer)
  }, [anyProcessing, images, load])

  // Keep the open photo's status in step with the polling above.
  useEffect(() => {
    if (!open || !images) return
    const fresh = images.find((i) => i.id === open.id)
    if (fresh && (fresh.tagStatus !== open.tagStatus || fresh.tags.length !== open.tags.length)) setOpen(fresh)
  }, [images]) // eslint-disable-line react-hooks/exhaustive-deps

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
      setResult(await api.upload(files))
    } catch (err) {
      if (err.body?.failed) setResult(err.body)
      else setError(err.message)
    } finally {
      setUploading(false)
      fileInput.current.value = ''
      load()
    }
  }

  async function logout() {
    await api.logout().catch(() => {})
    onLogout()
    navigate('/login', { replace: true })
  }

  function addFilter(tag) {
    const name = clean(tag)
    if (name && !filter.includes(name)) setFilter([...filter, name])
  }

  function submitSearch(e) {
    e.preventDefault()
    search.split(',').forEach((t) => addFilter(t))
    setSearch('')
  }

  const toggleFilter = (name) => setFilter(filter.includes(name) ? filter.filter((t) => t !== name) : [...filter, name])

  function tagsChanged(imageId, tags) {
    setOpen((o) => (o && o.id === imageId ? { ...o, tags } : o))
    setImages((list) => list && list.map((i) => (i.id === imageId ? { ...i, tags } : i)))
    load() // the tag list, and which images match the filter, may have changed
  }

  function retried(image) {
    setOpen((o) => (o && o.id === image.id ? image : o))
    setImages((list) => list && list.map((i) => (i.id === image.id ? image : i))) // now 'processing', so polling starts
  }

  function imageDeleted(imageId) {
    setOpen(null)
    setImages((list) => list && list.filter((i) => i.id !== imageId))
    load() // refresh the tag list and counts
  }

  const chooseFiles = () => fileInput.current.click()
  const filtering = filter.length > 0
  const suggestions = allTags.filter((t) => !filter.includes(t.name)).slice(0, MAX_SUGGESTIONS)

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

        <form className="search" onSubmit={submitSearch} role="search">
          <input
            type="search"
            aria-label="Search photos by tag"
            placeholder="Search by tag, e.g. beach or dog"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="submit" disabled={!search.trim()}>Search</button>
        </form>

        {(filtering || suggestions.length > 0) && (
          <div className="filters">
            {filter.map((name) => (
              <button key={name} className="chip active" onClick={() => toggleFilter(name)} aria-label={`Remove filter ${name}`}>
                {name} <span aria-hidden="true">×</span>
              </button>
            ))}
            {filtering && <button className="link" onClick={() => setFilter([])}>Clear filter</button>}
            {suggestions.map((t) => (
              <button key={t.name} className="chip" onClick={() => addFilter(t.name)} title={`${t.count} photo${t.count === 1 ? '' : 's'}`}>
                {t.name} <span className="muted">{t.count}</span>
              </button>
            ))}
          </div>
        )}

        {error && <p className="error" role="alert">{error}</p>}
        {result && <UploadSummary result={result} onClose={() => setResult(null)} />}

        {images === null && !error && <p className="muted">Loading…</p>}
        {images && images.length === 0 && !filtering && (
          <div className="empty">
            <p>No photos yet.</p>
            <p className="muted">Upload JPG, PNG or WebP images up to 10 MB each.</p>
            <button onClick={chooseFiles}>Upload images</button>
          </div>
        )}
        {images && images.length === 0 && filtering && (
          <div className="empty">
            <p>No photos found.</p>
            <p className="muted">No photo has {filter.length > 1 ? 'all of these tags' : 'that tag'}: {filter.join(', ')}.</p>
            <button onClick={() => setFilter([])}>Clear filter</button>
          </div>
        )}
        {images && images.length > 0 && (
          <ul className="grid">
            {images.map((img) => (
              <li key={img.id}>
                <button className="thumb" onClick={() => setOpen(img)} title={img.name}>
                  <img src={img.thumbUrl} alt={img.name} loading="lazy" />
                  {img.tagStatus === 'processing' && <span className="badge">Tagging…</span>}
                  {img.tagStatus === 'not tagged' && img.tags.length === 0 && <span className="badge">Not tagged</span>}
                </button>
                <div className="mini-tags">
                  {img.tags.slice(0, 3).map((t) => (
                    <button key={t.id} className="chip small" onClick={() => addFilter(t.name)} title={`Show photos tagged ${t.name}`}>{t.name}</button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>

      {open && (
        <div className="lightbox" role="dialog" aria-label={open.name} onClick={() => setOpen(null)}>
          <div className="viewer" onClick={(e) => e.stopPropagation()}>
            <figure>
              <img src={open.url} alt={open.name} />
              <figcaption className="caption">{open.name} · {open.width}×{open.height}</figcaption>
            </figure>
            <div className="side">
              <TagPanel image={open} onTags={(tags) => tagsChanged(open.id, tags)} onRetried={retried} />
              <DeleteImage key={open.id} image={open} onDeleted={imageDeleted} />
            </div>
          </div>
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
