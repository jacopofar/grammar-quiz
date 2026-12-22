export type TextDirection = 'ltr' | 'rtl' | 'auto'

const RTL_LANGUAGES = new Set([
  'ara', 'heb', 'arz', 'uig', 'pes', 'acm', 'urd', 'yid', 'pnb', 'oar',
  'ary', 'aii', 'afb', 'pus', 'snd', 'div', 'otk', 'tmr', 'syc', 'phn',
  'jpa', 'hbo', 'ajp', 'ayl', 'sdh', 'ckb', 'skr',
])

const AUTO_LANGUAGES = new Set([
  'apc', 'arq', 'ota', 'chg', 'lad', 'xqa', 'qxq', 'klj', 'zlm', 'zsm',
  'knc', 'swc', 'rhg', 'mfa', 'bal', 'kas',
])

export function textDirection(lang: string): TextDirection {
  if (RTL_LANGUAGES.has(lang)) {
    return 'rtl'
  }
  if (AUTO_LANGUAGES.has(lang)) {
    return 'auto'
  }
  return 'ltr'
}
