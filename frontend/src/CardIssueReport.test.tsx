import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import CardIssueReport from './CardIssueReport'
import type { Card } from './Quiz'

afterEach(cleanup)

const card: Card = {
  fromLanguage: 'English',
  toLanguage: 'German',
  fromId: 1,
  toId: 2,
  fromTxt: 'The cat is on the table',
  toTxt: 'Die Katze ist auf dem Tisch',
  toTokens: ['Die', 'Katze', '{{c1::ist}}', 'auf', 'dem', 'Tisch'],
  repetition: false,
  fromLanguageCode: 'eng',
  toLanguageCode: 'deu',
  hint: '',
  explanation: '',
}

test('gives every report option a distinct issue type', () => {
  render(<CardIssueReport card={card} onReportDone={vi.fn()} />)

  const options = screen.getAllByRole('option') as HTMLOptionElement[]
  const valuesByLabel = Object.fromEntries(
    options.map(option => [option.textContent, option.value])
  )

  expect(valuesByLabel).toEqual({
    'Choose problem type': '',
    'Wrong answer': 'WRONG',
    'Multiple valid answers': 'MULTI',
    'Other': 'OTHER',
  })
})

test('submits Other with its description', () => {
  const onReportDone = vi.fn()
  render(<CardIssueReport card={card} onReportDone={onReportDone} />)

  expect(screen.getByLabelText('Problem type')).toBeInTheDocument()
  expect(screen.getByLabelText('Description')).toBeInTheDocument()
  fireEvent.change(screen.getByRole('combobox'), {
    target: { value: 'OTHER' },
  })
  fireEvent.change(screen.getByPlaceholderText("what's up?"), {
    target: { value: 'The translation is wrong' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Report issue' }))

  expect(onReportDone).toHaveBeenCalledWith('OTHER', 'The translation is wrong')
})
