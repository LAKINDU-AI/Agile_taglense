import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import ForgotPassword from './ForgotPassword.jsx'
import ResetPassword from './ResetPassword.jsx'

function mockFetch(status, body) {
  globalThis.fetch = vi.fn().mockResolvedValue({ ok: status < 400, status, json: () => Promise.resolve(body) })
}

const at = (ui, url = '/') => render(<MemoryRouter initialEntries={[url]}>{ui}</MemoryRouter>)

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Forgot password (TS-12)', () => {
  it('TS-12: asks for a link and shows the answer', async () => {
    mockFetch(200, { message: 'If that email has an account, a reset link has been sent.' })
    at(<ForgotPassword />)
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect((await screen.findByRole('status')).textContent).toMatch(/reset link has been sent/)
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/password-reset/request', expect.objectContaining({ method: 'POST' }))
  })

  it('TS-12: shows the error for a bad email', async () => {
    mockFetch(400, { error: 'Enter a valid email address' })
    at(<ForgotPassword />)
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'nope' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/valid email/)
  })
})

describe('Reset password (TS-12)', () => {
  const fill = (a, b) => {
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: a } })
    fireEvent.change(screen.getByLabelText('Repeat new password'), { target: { value: b } })
    fireEvent.click(screen.getByRole('button', { name: 'Change password' }))
  }

  it('TS-12: sends the token from the link with the new password', async () => {
    mockFetch(200, { message: 'Password changed.' })
    at(<ResetPassword />, '/reset-password?token=abc123')
    fill('brand-new-pw', 'brand-new-pw')
    expect((await screen.findByText('Password changed')).tagName).toBe('H2')
    const [, options] = globalThis.fetch.mock.calls[0]
    expect(JSON.parse(options.body)).toEqual({ token: 'abc123', password: 'brand-new-pw' })
  })

  it('TS-12: does not send anything when the two passwords differ', () => {
    mockFetch(200, {})
    at(<ResetPassword />, '/reset-password?token=abc123')
    fill('brand-new-pw', 'different-pw')
    expect(screen.getByRole('alert').textContent).toMatch(/don't match/)
    expect(globalThis.fetch).not.toHaveBeenCalled()
  })

  it('TS-12: shows the server message for an expired link', async () => {
    mockFetch(400, { error: 'This reset link is invalid or has expired. Ask for a new one.' })
    at(<ResetPassword />, '/reset-password?token=old')
    fill('brand-new-pw', 'brand-new-pw')
    expect((await screen.findByRole('alert')).textContent).toMatch(/expired/)
  })

  it('TS-12: a link with no token can not be submitted', () => {
    mockFetch(200, {})
    at(<ResetPassword />, '/reset-password')
    expect(screen.getByRole('button', { name: 'Change password' }).disabled).toBe(true)
  })
})
