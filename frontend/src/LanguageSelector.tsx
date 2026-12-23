import { useEffect, useMemo, useState } from 'react'
import axios from 'axios'

interface Props {
  onSelected: (src: string[], tgt: string) => void
  loggedIn: boolean
}

interface Language {
  iso693_3: string
  name: string
}

function LanguageSelector(props: Props) {
  const [languages, setLanguages] = useState<Language[]>([])
  const [srcLangs, setSrcLangs] = useState<string[]>([])
  const [tgtLang, setTgtLang] = useState<string>()
  const [errorMsg, setErrorMsg] = useState<string>()
  const [search, setSearch] = useState<string>('')
  const [targetSearch, setTargetSearch] = useState<string>('')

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
    }
    loadLanguageList()
  }, [props.loggedIn])

  const sendSelection = () => {
    if (!tgtLang || srcLangs.length === 0){
      setErrorMsg('Please select a target language and at least 1 known languages')
    }
    else {
      setErrorMsg(undefined)
      props.onSelected(srcLangs, tgtLang)
    }
  }

  const toggleKnownLanguage = (code: string) => {
    setSrcLangs(prev =>
      prev.includes(code) ? prev.filter(c => c !== code) : [...prev, code]
    )
  }

  const sortedLanguages = useMemo(
    () => [...languages].sort((a, b) => a.name.localeCompare(b.name)),
    [languages],
  )
  const targetOptions = sortedLanguages
    .filter(l => !srcLangs.includes(l.iso693_3))
    .filter(l => l.name.toLowerCase().includes(targetSearch.trim().toLowerCase()) || l.iso693_3 === tgtLang)
  const knownOptions = sortedLanguages
    .filter(l => l.iso693_3 !== tgtLang)
    .filter(l => l.name.toLowerCase().includes(search.toLowerCase()))

  const selectedNames = srcLangs
    .map(code => languages.find(l => l.iso693_3 === code)?.name || code)
    .join(', ')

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
            <option key={l.iso693_3} value={l.iso693_3}>{l.name}</option>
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
            <label key={l.iso693_3} className="language-checkbox">
              <input
                type="checkbox"
                checked={srcLangs.includes(l.iso693_3)}
                onChange={() => toggleKnownLanguage(l.iso693_3)}
              />
              {l.name}
            </label>
          ))}
        </div>
        {srcLangs.length > 0 &&
          <p>Selected: {selectedNames}</p>
        }
      </div>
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
