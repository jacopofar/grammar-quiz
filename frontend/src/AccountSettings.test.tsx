import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import AccountSettings from './AccountSettings'

vi.mock('axios')

beforeEach(() => {
  vi.mocked(axios.post).mockReset()
})

afterEach(cleanup)

test('hides password form for SSO-only accounts', () => {
  render(<AccountSettings username="discorduser" hasPassword={false} />)

  expect(screen.getByText(/no password to change/i)).toBeInTheDocument()
  expect(screen.queryByLabelText('Current password')).not.toBeInTheDocument()
})

test('rejects mismatched new passwords without calling the API', () => {
  render(<AccountSettings username="alice" hasPassword={true} />)

  fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'old' } })
  fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'new' } })
  fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'other' } })
  fireEvent.click(screen.getByRole('button', { name: 'Change password' }))

  expect(screen.getByText('The new passwords do not match')).toBeInTheDocument()
  expect(axios.post).not.toHaveBeenCalled()
})

test('submits a password change', async () => {
  vi.mocked(axios.post).mockResolvedValue({ data: 'OK' })
  render(<AccountSettings username="alice" hasPassword={true} />)

  fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'old' } })
  fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'new' } })
  fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'new' } })
  fireEvent.click(screen.getByRole('button', { name: 'Change password' }))

  await waitFor(() => {
    expect(axios.post).toHaveBeenCalledWith('/account/password', {
      current_password: 'old',
      new_password: 'new',
    })
  })
})

test('requires typing the username before deleting the account', async () => {
  vi.mocked(axios.post).mockResolvedValue({ data: 'OK' })
  render(<AccountSettings username="alice" hasPassword={true} />)

  fireEvent.click(screen.getByRole('button', { name: 'Delete account...' }))
  expect(screen.getByText('Delete account permanently?')).toBeInTheDocument()

  const deleteButton = screen.getByRole('button', { name: 'Delete account permanently' })
  expect(deleteButton).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Type your username to confirm'), {
    target: { value: 'wrong' },
  })
  expect(deleteButton).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Type your username to confirm'), {
    target: { value: 'alice' },
  })
  expect(deleteButton).not.toBeDisabled()
  fireEvent.click(deleteButton)

  await waitFor(() => {
    expect(axios.post).toHaveBeenCalledWith('/account/delete', {
      confirm_username: 'alice',
    })
  })
})
