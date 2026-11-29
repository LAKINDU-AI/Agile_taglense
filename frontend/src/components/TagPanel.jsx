import { useState } from 'react'
import { api } from '../api.js'

const STATUS_TEXT = {
  processing: 'AI is tagging this photo…',
  'not tagged': 'Not tagged by AI yet. You can add tags yourself.',
  tagged: 'Tagged by AI. Fix or add tags below.',
}

// The score says how this label ranked against all the others the AI can choose from, not how sure it is.
// So only show a number when it's high, and don't claim certainty about a low one.
function confidenceText(score) {
  const pct = Math.round(score * 100)
  return pct >= 10 ? `top match, score ${pct}%` : 'a lower-ranked match'
}

// Add (TS-20), edit (TS-21) and remove (TS-22) tags on one image.
export default function TagPanel({ image, onTags, onRetried = () => {} }) {
  const [newTag, setNewTag] = useState('')
  const [editing, setEditing] = useState(null) // { id, value }
  const [error, setError] = useState('')

  async function run(action) {
    setError('')
    try {
      const body = await action()
      onTags(body.tags)
      return true
    } catch (err) {
      setError(err.message)
      return false
    }
  }

  async function add(e) {
    e.preventDefault()
    if (!newTag.trim()) return
    if (await run(() => api.addTag(image.id, newTag))) setNewTag('')
  }

  async function saveEdit(e) {
    e.preventDefault()
    if (await run(() => api.renameTag(image.id, editing.id, editing.value))) setEditing(null)
  }

  // TS-18: ask the AI to tag a photo again when it has no AI tags.
  async function retry() {
    setError('')
    try {
      const body = await api.retag(image.id)
      onRetried(body.image)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <section className="tag-panel" aria-label="Tags">
      <h3>Tags</h3>
      <p className="muted status" role="status">{STATUS_TEXT[image.tagStatus] || ''}</p>
      {image.tagStatus === 'not tagged' && (
        <button type="button" className="mini retry" onClick={retry}>Try AI tagging again</button>
      )}

      <ul className="tag-list">
        {image.tags.map((tag) => (
          <li key={tag.id} className={`tag ${tag.source}`}>
            {editing?.id === tag.id ? (
              <form onSubmit={saveEdit} className="tag-edit">
                <input
                  aria-label={`New name for ${tag.name}`}
                  value={editing.value}
                  autoFocus
                  onFocus={(e) => e.target.select()}
                  maxLength={40}
                  onChange={(e) => setEditing({ id: tag.id, value: e.target.value })}
                  onKeyDown={(e) => e.key === 'Escape' && (e.stopPropagation(), setEditing(null))}
                />
                <button type="submit" className="mini">Save</button>
              </form>
            ) : (
              <>
                <button
                  className="tag-name"
                  title={tag.source === 'ai' ? `AI suggestion, ${confidenceText(tag.confidence)}. Click to rename.` : 'Click to rename'}
                  onClick={() => { setError(''); setEditing({ id: tag.id, value: tag.name }) }}
                >
                  {tag.source === 'ai' && <span className="ai-badge" aria-hidden="true">AI</span>}
                  {tag.name}
                </button>
                <button
                  className="tag-remove"
                  aria-label={`Remove tag ${tag.name}`}
                  onClick={() => run(() => api.removeTag(image.id, tag.id))}
                >×</button>
              </>
            )}
          </li>
        ))}
        {image.tags.length === 0 && image.tagStatus !== 'processing' && <li className="muted">No tags yet.</li>}
      </ul>

      <form onSubmit={add} className="tag-add">
        <input
          aria-label="Add a tag"
          placeholder="Add a tag"
          value={newTag}
          maxLength={40}
          onChange={(e) => setNewTag(e.target.value)}
        />
        <button type="submit" className="mini" disabled={!newTag.trim()}>Add</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
