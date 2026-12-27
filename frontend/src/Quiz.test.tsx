import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import Quiz, { type Card } from './Quiz'

vi.mock('axios', () => ({ default: { post: vi.fn() } }))

afterEach(cleanup)

const card: Card = {
  fromLanguage: 'English',
  toLanguage: 'German',
  fromId: 1,
  toId: 2,
  fromTxt: 'The cat',
  toTxt: 'Die Katze',
  toTokens: ['Die', '{{c1::Katze}}'],
  repetition: false,
  fromLanguageCode: 'eng',
  toLanguageCode: 'deu',
  hint: '',
  explanation: '',
}

test('explains a repetition only when the missed card returns', () => {
  const dog = {
    ...card, fromId: 3, toId: 4, fromTxt: 'The dog',
    toTxt: 'Der Hund', toTokens: ['Der', '{{c1::Hund}}'],
  }
  render(<Quiz cards={[card, dog]} loggedIn={false} />)

  function answer(value: string) {
    fireEvent.change(screen.getByRole('textbox'), { target: { value } })
    fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
    fireEvent.click(screen.getByRole('button', { name: 'Next card' }))
  }

  expect(screen.queryByText(/try again/i)).not.toBeInTheDocument()
  answer('Hund')
  expect(screen.getByText('The dog')).toBeInTheDocument()
  expect(screen.queryByText(/try again/i)).not.toBeInTheDocument()
  answer('Hund')
  expect(screen.getByText('The cat')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent(/try again.*incorrect/i)
  answer('Katze')
  expect(screen.getByText('Test results')).toBeInTheDocument()
})
