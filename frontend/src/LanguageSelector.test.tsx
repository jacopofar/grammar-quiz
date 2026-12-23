import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import axios from 'axios'
import LanguageSelector from './LanguageSelector'

vi.mock('axios')

afterEach(cleanup)

test('defaults to English, highlights it, and sorts languages alphabetically', async () => {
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
  const english = screen.getByRole('checkbox', { name: 'English' })
  expect(english).toBeChecked()
  expect(english.closest('label')).toHaveClass('preferred-language')
  expect(screen.getByText('Selected: English')).toBeInTheDocument()
  expect(screen.getByText(/CEFR levels/)).toBeInTheDocument()
  expect(screen.getByText('CEFR level')).toBeInTheDocument()

  const knownLanguages = Array.from(document.querySelectorAll('.language-checkbox'))
    .map(label => label.textContent)
    .slice(0, 3)
  expect(knownLanguages).toEqual(['Arabic', 'English', 'German'])
  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'Arabic',
    'German',
  ])

  fireEvent.click(english)
  expect(screen.queryByText('CEFR level')).not.toBeInTheDocument()
  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'Arabic',
    'English',
    'German',
  ])
})

test('shows filtered target languages as the search box is typed in', async () => {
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

  const search = screen.getByLabelText('Search languages to exercise')
  fireEvent.change(search, { target: { value: 'ger' } })

  expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual([
    'Choose language to exercise',
    'German',
  ])
  const germanResult = screen.getByRole('button', { name: 'German' })
  fireEvent.click(germanResult)

  expect(screen.getByLabelText('Language to exercise')).toHaveValue('deu')
  expect(search).toHaveValue('')
  expect(screen.queryByRole('button', { name: 'German' })).not.toBeInTheDocument()

  fireEvent.change(search, { target: { value: 'zzz' } })
  expect(screen.getByText('No matching languages')).toBeInTheDocument()
})

test('shows CEFR filter for English and sends selected levels', async () => {
  const onSelected = vi.fn()
  vi.mocked(axios.get).mockResolvedValue({
    data: {
      languages: [
        { iso693_3: 'deu', name: 'German' },
        { iso693_3: 'eng', name: 'English' },
      ],
    },
  })

  render(<LanguageSelector onSelected={onSelected} loggedIn={false} />)
  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'German' })).toBeInTheDocument()
  })
  expect(screen.getByText('CEFR level')).toBeInTheDocument()

  fireEvent.click(screen.getByRole('checkbox', { name: 'A1' }))
  fireEvent.change(screen.getByLabelText('Language to exercise'), {
    target: { value: 'deu' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Start learning!' }))

  expect(onSelected).toHaveBeenCalledWith(['eng'], 'deu', ['A1'])
})
