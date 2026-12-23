import { useEffect, useMemo, useState } from 'react'
import axios from 'axios'
import { formatSentenceCount, isLowSentenceCount } from './languageCount'

interface Props {
  onSelected: (src: string[], tgt: string, cefrLevels: string[]) => void
  loggedIn: boolean
}

const CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']

interface Language {
  iso693_3: string
  name: string
  sentence_count?: number
}

function languageLabel(language: Language): string {
  return `${language.name} (${formatSentenceCount(language.sentence_count ?? 0)})`
}

function lowDataClass(language: Language): string {
  return isLowSentenceCount(language.sentence_count ?? 0) ? ' low-data-language' : ''
}

function LanguageSelector(props: Props) {
  const [languages, setLanguages] = useState<Language[]>([])
  const [srcLangs, setSrcLangs] = useState<string[]>([])
  const [tgtLang, setTgtLang] = useState<string>()
  const [errorMsg, setErrorMsg] = useState<string>()
  const [search, setSearch] = useState<string>('')
  const [targetSearch, setTargetSearch] = useState<string>('')
  const [cefrLevels, setCefrLevels] = useState<string[]>([])

  useEffect(() => {
    async function loadLanguageList() {
        const langs = (await axios.get('/languages')).data
        setLanguages(langs.languages)
        // if the user is logged in, retrieve their latest languages
        // and initialize the form to them
        if (langs.selected) {
          setSrcLangs(langs.selected.src_langs)
          setTgtLang(langs.selected.tgt_lang)
        }
        else if (langs.languages.some((l: Language) => l.iso693_3 === 'eng')) {
          setSrcLangs(['eng'])
        }
    }
    loadLanguageList()
  }, [props.loggedIn])

  const sendSelection = () => {
    if (!tgtLang || srcLangs.length === 0){
      setErrorMsg('Please select a target language and at least 1 known languages')
    }
    else {
      setErrorMsg(undefined)
      props.onSelected(srcLangs, tgtLang, srcLangs.includes('eng') ? cefrLevels : [])
    }
  }

  const toggleKnownLanguage = (code: string) => {
    setSrcLangs(prev =>
      prev.includes(code) ? prev.filter(c => c !== code) : [...prev, code]
    )
  }

  const toggleCefrLevel = (level: string) => {
    setCefrLevels(prev =>
      prev.includes(level) ? prev.filter(c => c !== level) : [...prev, level]
    )
  }

  const sortedLanguages = useMemo(
    () => [...languages].sort((a, b) => a.name.localeCompare(b.name)),
    [languages],
  )
  const availableTargetLanguages = sortedLanguages.filter(l => !srcLangs.includes(l.iso693_3))
  const filteredTargetOptions = availableTargetLanguages.filter(l =>
    l.name.toLowerCase().includes(targetSearch.trim().toLowerCase())
  )
  const targetOptions = availableTargetLanguages.filter(
    l => l.name.toLowerCase().includes(targetSearch.trim().toLowerCase()) || l.iso693_3 === tgtLang
  )
  const knownOptions = sortedLanguages
    .filter(l => l.iso693_3 !== tgtLang)
    .filter(l => l.name.toLowerCase().includes(search.toLowerCase()))

  const selectedNames = srcLangs
    .map(code => {
      const language = languages.find(l => l.iso693_3 === code)
      return language ? languageLabel(language) : code
    })
    .join(', ')
  const englishSelected = srcLangs.includes('eng')

  return (
    <form
      className="ui form"
      onSubmit={(e) => {
        e.preventDefault()
        sendSelection()
      }}
    >
      <div className="field">
        <label htmlFor="target-language">Language to exercise</label>
        <input
          type="text"
          className="target-language-search"
          aria-label="Search languages to exercise"
          placeholder="Search languages..."
          value={targetSearch}
          onChange={(e) => setTargetSearch(e.target.value)}
        />
        {targetSearch.trim() !== '' &&
          <div className="target-language-results" role="group" aria-label="Matching languages to exercise">
            {filteredTargetOptions.length === 0 ?
              <p className="target-language-empty">No matching languages</p>
            :
              filteredTargetOptions.map(l => (
                <button
                  key={l.iso693_3}
                  type="button"
                  className={`target-language-option${lowDataClass(l)}`}
                  onClick={() => {
                    setTgtLang(l.iso693_3)
                    setTargetSearch('')
                  }}
                >
                  {languageLabel(l)}
                </button>
              ))
            }
          </div>
        }
        <select
          id="target-language"
          value={tgtLang || ''}
          onChange={(e) => {
            setTgtLang(e.target.value || undefined)
            setTargetSearch('')
          }}
        >
          <option value="">Choose language to exercise</option>
          {targetOptions.map(l => (
            <option
              key={l.iso693_3}
              value={l.iso693_3}
              className={lowDataClass(l).trim() || undefined}
            >
              {languageLabel(l)}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="known-languages-search">Known languages</label>
        <input
          id="known-languages-search"
          type="text"
          placeholder="Search known languages..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <div className="language-checkboxes">
          {knownOptions.map(l => (
            <label
              key={l.iso693_3}
              className={`language-checkbox${l.iso693_3 === 'eng' ? ' preferred-language' : ''}${lowDataClass(l)}`}
              title={l.iso693_3 === 'eng' ? 'Common starting language' : undefined}
            >
              <input
                type="checkbox"
                checked={srcLangs.includes(l.iso693_3)}
                onChange={() => toggleKnownLanguage(l.iso693_3)}
              />
              {l.name} <span className="sentence-count">({formatSentenceCount(l.sentence_count ?? 0)})</span>
            </label>
          ))}
        </div>
        {srcLangs.length > 0 &&
          <p>Selected: {selectedNames}</p>
        }
      </div>
      <p className="cefr-note">
        English source sentences are tagged with estimated CEFR levels (A1-C2). Select English as a known language to filter by level.
      </p>
      {englishSelected &&
        <div className="field">
          <label>CEFR level</label>
          <div className="language-checkboxes cefr-checkboxes">
            {CEFR_LEVELS.map(level => (
              <label key={level} className="language-checkbox">
                <input
                  type="checkbox"
                  checked={cefrLevels.includes(level)}
                  onChange={() => toggleCefrLevel(level)}
                />
                {level}
              </label>
            ))}
          </div>
          <p className="cefr-note">Leave all levels unchecked to include every level.</p>
        </div>
      }
      <button className="ui primary button" type="submit">Start learning!</button>
      {errorMsg &&
        <label className="ui red prompt label">
          {errorMsg}
        </label>
      }
    </form>
  )
}

export default LanguageSelector
