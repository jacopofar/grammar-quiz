import { expect, test } from 'vitest'
import { textDirection } from './textDirection'

test('maps Tatoeba right-to-left language codes', () => {
  expect(textDirection('ara')).toBe('rtl')
  expect(textDirection('heb')).toBe('rtl')
  expect(textDirection('ckb')).toBe('rtl')
})

test('maps Tatoeba auto-direction language codes', () => {
  expect(textDirection('arq')).toBe('auto')
  expect(textDirection('zlm')).toBe('auto')
  expect(textDirection('ota')).toBe('auto')
})

test('defaults other languages to left-to-right', () => {
  expect(textDirection('eng')).toBe('ltr')
  expect(textDirection('deu')).toBe('ltr')
  expect(textDirection('unknown')).toBe('ltr')
})
