import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test, vi } from 'vitest'
import ClozeCard from './ClozeCard'
import type { Card } from './Quiz'

const card: Card = {
  fromLanguage: 'English',
  toLanguage: 'German',
  fromId: 1,
  toId: 2,
  fromTxt: 'The secret is here',
  toTxt: 'Das Geheimnis ist hier',
  toTokens: ['Das', '{{c1::Geheimnis}}', 'ist', 'hier'],
  repetition: false,
  fromLanguageCode: 'eng',
  toLanguageCode: 'deu',
  hint: '',
  explanation: '',
}

test('does not render cloze answers on the initial render', () => {
  // Server rendering captures the first render before effects run, which is
  // when a new card used to briefly show the raw cloze answer.
  const html = renderToStaticMarkup(
    <ClozeCard
      card={card}
      loggedIn={false}
      onAnswer={vi.fn()}
      onNextCard={vi.fn()}
      onTrouble={vi.fn()}
      onNoteTaking={vi.fn()}
    />
  )

  expect(html).not.toContain('{{c1::Geheimnis}}')
  expect(html).not.toContain('Geheimnis')
  expect(html).toContain('<input')
})

test('sets RTL direction on source, target form, and cloze input', () => {
  const rtlCard: Card = {
    ...card,
    toLanguage: 'Arabic',
    toTxt: 'مرحبا بالعالم',
    toTokens: ['مرحبا', '{{c1::بالعالم}}'],
    toLanguageCode: 'ara',
  }
  const html = renderToStaticMarkup(
    <ClozeCard
      card={rtlCard}
      loggedIn={false}
      onAnswer={vi.fn()}
      onNextCard={vi.fn()}
      onTrouble={vi.fn()}
      onNoteTaking={vi.fn()}
    />
  )

  expect(html).toMatch(/<form[^>]*dir="rtl"/)
  expect(html).toMatch(/<input[^>]*dir="rtl"/)
})

test('uses auto direction for ambiguous target languages', () => {
  const autoCard: Card = {
    ...card,
    toLanguage: 'Arabic (auto)',
    toTxt: '...',
    toTokens: ['{{c1::...}}'],
    toLanguageCode: 'arq',
  }
  const html = renderToStaticMarkup(
    <ClozeCard
      card={autoCard}
      loggedIn={false}
      onAnswer={vi.fn()}
      onNextCard={vi.fn()}
      onTrouble={vi.fn()}
      onNoteTaking={vi.fn()}
    />
  )

  expect(html).toMatch(/<form[^>]*dir="auto"/)
  expect(html).toMatch(/<input[^>]*dir="auto"/)
})
