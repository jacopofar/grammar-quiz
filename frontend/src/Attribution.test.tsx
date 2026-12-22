import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import Attribution from './Attribution'
import Faq from './Faq'

afterEach(cleanup)

test('shows the Tatoeba attribution and license links', () => {
  render(<Attribution />)

  expect(screen.getByRole('link', { name: 'Tatoeba' })).toHaveAttribute(
    'href',
    'https://tatoeba.org/'
  )
  expect(screen.getByRole('link', { name: 'CC BY 2.0 FR' })).toHaveAttribute(
    'href',
    'https://creativecommons.org/licenses/by/2.0/fr/'
  )
  expect(screen.getByRole('link', { name: "Tatoeba's Terms of Use" })).toHaveAttribute(
    'href',
    'https://tatoeba.org/en/terms_of_use#section-6'
  )
})

test('explains sentence attribution and license in the FAQ', () => {
  render(<Faq />)

  expect(screen.getByText(/Where do the sentences come from/)).toBeInTheDocument()
  expect(screen.getByText(/CC BY 2\.0 FR/)).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: /Tatoeba/ }).length).toBeGreaterThan(0)
})
