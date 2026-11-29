import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import DeleteImage from './DeleteImage.jsx'

const image = { id: 5, name: 'beach.jpg' }

function mockFetch(status, body = {}) {
  globalThis.fetch = vi.fn().mockResolvedValue({ ok: status < 400, status, json: () => Promise.resolve(body) })
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('DeleteImage', () => {
  it('TS-16: asks to confirm first and does not delete yet', () => {
    mockFetch(200)
    render(<DeleteImage image={image} onDeleted={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Delete photo' }))
    expect(screen.getByText(/can't be undone/)).toBeTruthy()
    expect(globalThis.fetch).not.toHaveBeenCalled()
  })

  it('TS-16: cancel keeps the photo', () => {
    mockFetch(200)
    const onDeleted = vi.fn()
    render(<DeleteImage image={image} onDeleted={onDeleted} />)
    fireEvent.click(screen.getByRole('button', { name: 'Delete photo' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.getByRole('button', { name: 'Delete photo' })).toBeTruthy()
    expect(onDeleted).not.toHaveBeenCalled()
  })

  it('TS-16: confirming sends the delete and tells the gallery', async () => {
    mockFetch(200, { deleted: 5 })
    const onDeleted = vi.fn()
    render(<DeleteImage image={image} onDeleted={onDeleted} />)
    fireEvent.click(screen.getByRole('button', { name: 'Delete photo' }))
    fireEvent.click(screen.getByRole('button', { name: 'Yes, delete' }))
    await vi.waitFor(() => expect(onDeleted).toHaveBeenCalledWith(5))
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/images/5', expect.objectContaining({ method: 'DELETE' }))
  })

  it('TS-16: shows the error and keeps the photo when the server fails', async () => {
    mockFetch(500, { error: 'Something went wrong' })
    const onDeleted = vi.fn()
    render(<DeleteImage image={image} onDeleted={onDeleted} />)
    fireEvent.click(screen.getByRole('button', { name: 'Delete photo' }))
    fireEvent.click(screen.getByRole('button', { name: 'Yes, delete' }))
    await screen.findByRole('alert')
    expect(onDeleted).not.toHaveBeenCalled()
  })
})
