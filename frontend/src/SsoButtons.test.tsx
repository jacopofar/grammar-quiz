import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import SsoButtons from './SsoButtons'

vi.mock('axios')

afterEach(cleanup)

test('disables providers reported as unavailable', async () => {
  vi.mocked(axios.get).mockResolvedValue({
    data: { google: true, discord: false },
  })

  render(<SsoButtons />)
  const google = screen.getByRole('button', { name: /Google account/i })
  const discord = screen.getByRole('button', { name: /Discord account/i })

  expect(google).toBeDisabled()
  expect(discord).toBeDisabled()
  await waitFor(() => expect(google).not.toBeDisabled())
  expect(discord).toBeDisabled()
})
