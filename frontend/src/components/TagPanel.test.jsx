import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import TagPanel from './TagPanel.jsx'

const image = {
  id: 7,
  tagStatus: 'tagged',
  tags: [
    { id: 1, name: 'dog', source: 'ai', confidence: 0.8 },
    { id: 2, name: 'holiday', source: 'manual', confidence: null },
  ],
}

function mockFetch(status, body) {
  globalThis.fetch = vi.fn().mockResolvedValue({ ok: status < 400, status, json: () => Promise.resolve(body) })
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('TagPanel', () => {
  it('TS-20: adds a tag and passes the new list up', async () => {
    const tags = [...image.tags, { id: 3, name: 'beach', source: 'manual', confidence: null }]
    mockFetch(201, { tags })
    const onTags = vi.fn()
    render(<TagPanel image={image} onTags={onTags} />)
    fireEvent.change(screen.getByLabelText('Add a tag'), { target: { value: 'Beach' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    await vi.waitFor(() => expect(onTags).toHaveBeenCalledWith(tags))
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/images/7/tags', expect.objectContaining({ method: 'POST' }))
  })

  it('TS-20: shows the server message when the tag already exists', async () => {
    mockFetch(409, { error: 'This image already has the tag "dog"' })
    const onTags = vi.fn()
    render(<TagPanel image={image} onTags={onTags} />)
    fireEvent.change(screen.getByLabelText('Add a tag'), { target: { value: 'dog' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'This image already has the tag "dog"')
    expect(onTags).not.toHaveBeenCalled()
  })

  it('TS-21: renames a tag from the inline editor', async () => {
    mockFetch(200, { tags: [{ id: 1, name: 'puppy', source: 'manual', confidence: null }] })
    const onTags = vi.fn()
    render(<TagPanel image={image} onTags={onTags} />)
    fireEvent.click(screen.getByRole('button', { name: 'dog' }))
    fireEvent.change(screen.getByLabelText('New name for dog'), { target: { value: 'puppy' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await vi.waitFor(() => expect(onTags).toHaveBeenCalled())
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/images/7/tags/1', expect.objectContaining({ method: 'PATCH' }))
  })

  it('TS-22: removes a tag', async () => {
    mockFetch(200, { tags: [image.tags[1]] })
    const onTags = vi.fn()
    render(<TagPanel image={image} onTags={onTags} />)
    fireEvent.click(screen.getByRole('button', { name: 'Remove tag dog' }))
    await vi.waitFor(() => expect(onTags).toHaveBeenCalledWith([image.tags[1]]))
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/images/7/tags/1', expect.objectContaining({ method: 'DELETE' }))
  })

  it('TS-17: tells the user while the AI is still tagging', () => {
    render(<TagPanel image={{ ...image, tags: [], tagStatus: 'processing' }} onTags={vi.fn()} />)
    expect(screen.getByRole('status').textContent).toMatch(/AI is tagging/)
  })
})

describe('TagPanel retry (TS-18)', () => {
  const untagged = { id: 9, tagStatus: 'not tagged', tags: [] }

  it('TS-18: offers a retry only when the photo is not tagged', () => {
    mockFetch(200, {})
    render(<TagPanel image={untagged} onTags={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Try AI tagging again' })).toBeTruthy()
    cleanup()
    render(<TagPanel image={image} onTags={vi.fn()} />)
    expect(screen.queryByRole('button', { name: 'Try AI tagging again' })).toBeNull()
  })

  it('TS-18: retry asks the server and passes the updated photo up', async () => {
    const updated = { ...untagged, tagStatus: 'processing' }
    mockFetch(202, { image: updated })
    const onRetried = vi.fn()
    render(<TagPanel image={untagged} onTags={vi.fn()} onRetried={onRetried} />)
    fireEvent.click(screen.getByRole('button', { name: 'Try AI tagging again' }))
    await vi.waitFor(() => expect(onRetried).toHaveBeenCalledWith(updated))
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/images/9/retag', expect.objectContaining({ method: 'POST' }))
  })

  it('TS-18: shows the server message when retry is refused', async () => {
    mockFetch(409, { error: 'AI tagging is switched off on this server' })
    render(<TagPanel image={untagged} onTags={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Try AI tagging again' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/switched off/)
  })

  it('TS-18: says when the AI is working on it', () => {
    render(<TagPanel image={{ ...untagged, tagStatus: 'processing' }} onTags={vi.fn()} />)
    expect(screen.getByRole('status').textContent).toMatch(/AI is tagging/)
    expect(screen.queryByRole('button', { name: 'Try AI tagging again' })).toBeNull()
  })
})
