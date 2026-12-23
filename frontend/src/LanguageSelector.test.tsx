import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import LanguageSelector from './LanguageSelector'

vi.mock('axios')

afterEach(cleanup)

test('sorts target options and known languages alphabetically', async () => {
  vi.mocked(axios.get).mockResolvedValue({
    data: {
      languages: [
        { iso693_3: 'deu', name: 'German' },
        { iso693_3: 'ara', name: 'Arabic' },
        { iso693_3: 'eng', name: 'English' },
      ],
    },
  })

  render(<LanguageSelector onSelected={vi.fn()} loggedIn={false} />)

  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'Arabic' })).toBeInTheDocument()
  })
  const options = screen.getAllByRole('option').map(option => option.textContent)
  expect(options).toEqual(['Choose language to exercise', 'Arabic', 'English', 'German'])

  const checkboxes = screen.getAllByRole('checkbox')
  const knownLanguages = checkboxes.map(checkbox => checkbox.closest('label')?.textContent)
  expect(knownLanguages).toEqual(['Arabic', 'English', 'German'])
})

test('filters target options with the language search box', async () => {
  vi.mocked(axios.get).mockResolvedValue({
    data: {
      languages: [
        { iso693_3: 'deu', name: 'German' },
        { iso693_3: 'ara', name: 'Arabic' },
        { iso693_3: 'eng', name: 'English' },
      ],
    },
  })

  render(<LanguageSelector onSelected={vi.fn()} loggedIn={false} />)
  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'Arabic' })).toBeInTheDocument()
  })

  fireEvent.change(screen.getByLabelText('Search languages to exercise'), {
    target: { value: 'ger' },
  })

  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'German',
  ])
})
