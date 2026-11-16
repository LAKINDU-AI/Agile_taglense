import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import AuthForm from './AuthForm.jsx'

function mockFetch(status, body) {
  globalThis.fetch = vi.fn().mockResolvedValue({ ok: status < 400, status, json: () => Promise.resolve(body) })
}

function fillAndSubmit(email, password, button) {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
  fireEvent.click(screen.getByRole('button', { name: button }))
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('AuthForm', () => {
  it('TS-10: shows the server error when the password is wrong', async () => {
    mockFetch(401, { error: 'Incorrect email or password' })
    const onAuth = vi.fn()
    render(<MemoryRouter><AuthForm mode="login" onAuth={onAuth} /></MemoryRouter>)
    fillAndSubmit('alice@example.com', 'wrongpass1', 'Log in')
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'Incorrect email or password')
    expect(onAuth).not.toHaveBeenCalled()
  })

  it('TS-9: shows "Email already in use" on sign-up', async () => {
    mockFetch(409, { error: 'Email already in use' })
    render(<MemoryRouter><AuthForm mode="register" onAuth={vi.fn()} /></MemoryRouter>)
    fillAndSubmit('alice@example.com', 'password123', 'Sign up')
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'Email already in use')
  })

  it('TS-9: signs the user in after a successful sign-up', async () => {
    mockFetch(201, { user: { id: 1, email: 'alice@example.com' } })
    const onAuth = vi.fn()
    render(<MemoryRouter><AuthForm mode="register" onAuth={onAuth} /></MemoryRouter>)
    fillAndSubmit('alice@example.com', 'password123', 'Sign up')
    await vi.waitFor(() => expect(onAuth).toHaveBeenCalledWith({ id: 1, email: 'alice@example.com' }))
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/register', expect.objectContaining({ method: 'POST' }))
  })
})
