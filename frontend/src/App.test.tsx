import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import App from './App'

vi.mock('axios')

const languages = [
  { iso693_3: 'eng', name: 'English', sentence_count: 2_000_000 },
  { iso693_3: 'deu', name: 'German', sentence_count: 25_000 },
]

beforeEach(() => {
  vi.mocked(axios.get).mockImplementation((url: string) => {
    if (url === '/login/whoami') {
      return Promise.resolve({ data: { authenticated: false } })
    }
    if (url === '/languages') {
      return Promise.resolve({ data: { languages } })
    }
    return Promise.reject(new Error(`Unexpected request: ${url}`))
  })
})

afterEach(cleanup)

// not really a meaningful test :( But TDD in this context seems unlikely
test('renders the title', async () => {
  render(<App />)
  const welcomeText = await screen.findByText(/Grammar quiz/i)
  expect(welcomeText).toBeInTheDocument()
})

test('shows the language selectors and menu links', async () => {
  render(<App />)
  expect(await screen.findByText('Language to exercise')).toBeInTheDocument()
  expect((await screen.findAllByText(/German/)).length).toBeGreaterThan(0)
  expect(screen.getByRole('link', { name: 'Grammar quiz' })).toHaveAttribute('href', './')

  fireEvent.click(screen.getByText('Menu'))
  expect(screen.getByText('FAQ')).toBeInTheDocument()
})
