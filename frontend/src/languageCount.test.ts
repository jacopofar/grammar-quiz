import { expect, test } from 'vitest'
import { formatSentenceCount, isLowSentenceCount } from './languageCount'

test('formats sentence counts with K and M suffixes', () => {
  expect(formatSentenceCount(0)).toBe('0')
  expect(formatSentenceCount(999)).toBe('999')
  expect(formatSentenceCount(1_000)).toBe('1K')
  expect(formatSentenceCount(1_500)).toBe('1.5K')
  expect(formatSentenceCount(12_345)).toBe('12.3K')
  expect(formatSentenceCount(1_000_000)).toBe('1M')
  expect(formatSentenceCount(2_500_000)).toBe('2.5M')
})

test('marks language counts below one thousand as low data', () => {
  expect(isLowSentenceCount(0)).toBe(true)
  expect(isLowSentenceCount(999)).toBe(true)
  expect(isLowSentenceCount(1000)).toBe(false)
})
