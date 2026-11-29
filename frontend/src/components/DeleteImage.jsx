import { useState } from 'react'
import { api } from '../api.js'

// Delete one image (TS-16). Asks once more first, because deleting can't be undone.
export default function DeleteImage({ image, onDeleted }) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function remove() {
    setBusy(true)
    setError('')
    try {
      await api.deleteImage(image.id)
      onDeleted(image.id)
    } catch (err) {
      // 404 means it is already gone, so treat that as deleted too.
      if (err.status === 404) onDeleted(image.id)
      else setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="delete-image" aria-label="Delete photo">
      {!confirming ? (
        <button className="secondary danger" onClick={() => setConfirming(true)}>Delete photo</button>
      ) : (
        <div role="alertdialog" aria-label="Confirm delete">
          <p>Delete “{image.name}” and its tags? This can't be undone.</p>
          <button className="danger-solid" onClick={remove} disabled={busy}>{busy ? 'Deleting…' : 'Yes, delete'}</button>
          <button className="secondary" onClick={() => setConfirming(false)} disabled={busy}>Cancel</button>
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
