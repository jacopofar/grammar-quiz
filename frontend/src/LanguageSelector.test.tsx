import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import LanguageSelector from './LanguageSelector'

vi.mock('axios')

afterEach(cleanup)

const languages = [
  { iso693_3: 'deu', name: 'German', sentence_count: 25_000 },
  { iso693_3: 'ara', name: 'Arabic', sentence_count: 500 },
  { iso693_3: 'eng', name: 'English', sentence_count: 2_000_000 },
]

test('defaults to English, highlights it, formats counts, and greys low-data languages', async () => {
  vi.mocked(axios.get).mockResolvedValue({ data: { languages } })

  render(<LanguageSelector onSelected={vi.fn()} loggedIn={false} />)

  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'Arabic (500)' })).toBeInTheDocument()
  })
  const english = screen.getByRole('checkbox', { name: /English/ })
  expect(english).toBeChecked()
  expect(english.closest('label')).toHaveClass('preferred-language')
  expect(screen.getByText('Selected: English (2M)')).toBeInTheDocument()
  expect(screen.getByText(/CEFR levels/)).toBeInTheDocument()
  expect(screen.getByText('CEFR level')).toBeInTheDocument()

  const knownLanguages = Array.from(document.querySelectorAll('.language-checkbox'))
    .map(label => label.textContent)
    .slice(0, 3)
  expect(knownLanguages).toEqual(['Arabic (500)', 'English (2M)', 'German (25K)'])
  const arabicCheckbox = screen.getByRole('checkbox', { name: /Arabic/ })
  expect(arabicCheckbox.closest('label')).toHaveClass('low-data-language')
  expect(screen.getByRole('option', { name: 'Arabic (500)' })).toHaveClass('low-data-language')
  expect(screen.getByRole('option', { name: 'German (25K)' })).not.toHaveClass('low-data-language')
  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'Arabic (500)',
    'German (25K)',
  ])

  fireEvent.click(english)
  expect(screen.queryByText('CEFR level')).not.toBeInTheDocument()
  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'Arabic (500)',
    'English (2M)',
    'German (25K)',
  ])
})

test('shows filtered target languages as the search box is typed in', async () => {
  vi.mocked(axios.get).mockResolvedValue({ data: { languages } })

  render(<LanguageSelector onSelected={vi.fn()} loggedIn={false} />)
  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'Arabic (500)' })).toBeInTheDocument()
  })

  const search = screen.getByLabelText('Search languages to exercise')
  fireEvent.change(search, { target: { value: 'ger' } })

  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'German (25K)',
  ])
  const germanResult = screen.getByRole('button', { name: 'German (25K)' })
  fireEvent.click(germanResult)

  expect(screen.getByLabelText('Language to exercise')).toHaveValue('deu')
  expect(search).toHaveValue('')
  expect(screen.queryByRole('button', { name: 'German (25K)' })).not.toBeInTheDocument()

  fireEvent.change(search, { target: { value: 'zzz' } })
  expect(screen.getByText('No matching languages')).toBeInTheDocument()
})

test('shows CEFR filter for English and sends selected levels', async () => {
  const onSelected = vi.fn()
  vi.mocked(axios.get).mockResolvedValue({
    data: {
      languages: [
        { iso693_3: 'deu', name: 'German', sentence_count: 25_000 },
        { iso693_3: 'eng', name: 'English', sentence_count: 2_000_000 },
      ],
    },
  })

  render(<LanguageSelector onSelected={onSelected} loggedIn={false} />)
  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'German (25K)' })).toBeInTheDocument()
  })
  expect(screen.getByText('CEFR level')).toBeInTheDocument()

  fireEvent.click(screen.getByRole('checkbox', { name: 'A1' }))
  fireEvent.change(screen.getByLabelText('Language to exercise'), {
    target: { value: 'deu' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Start learning!' }))

  expect(onSelected).toHaveBeenCalledWith(['eng'], 'deu', ['A1'])
})
