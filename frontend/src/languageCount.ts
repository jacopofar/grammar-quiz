function compactNumber(value: number): string {
  return value.toFixed(1).replace(/\.0$/, '')
}

export function formatSentenceCount(count: number): string {
  if (count >= 1_000_000) {
    return `${compactNumber(count / 1_000_000)}M`
  }
  if (count >= 1_000) {
    return `${compactNumber(count / 1_000)}K`
  }
  return String(count)
}

export function isLowSentenceCount(count: number): boolean {
  return count < 1000
}
