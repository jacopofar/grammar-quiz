import axios from 'axios'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'


import LanguageSelector from './LanguageSelector'
import Quiz, { Card } from './Quiz'

function Study(props: {loggedIn: boolean}) {
  const [sourceTargetLanguage, setSourceTargetLanguage] = useState<{src: string[], tgt: string, cefrLevels: string[]}>()
  const [quizCards, setQuizCards] = useState<Card[]>()
  const [loading, setLoading] = useState<boolean>(false)
  const [errorMessage, setErrorMessage] = useState<string>('')

  // draw the cards
  useEffect(() => {
    if (typeof sourceTargetLanguage === 'undefined'){
      return
    }
    async function getQuizCards() {
      try {
        const cards = (await axios.post('/draw_cards', {
          target_lang: sourceTargetLanguage?.tgt,
          source_langs: sourceTargetLanguage?.src,
          cefr_levels: sourceTargetLanguage?.cefrLevels
        })).data
        setQuizCards(cards.map((c: any) => ({
          fromId: c.from_id,
          fromLanguage: c.from_language,
          fromTxt: c.from_text,
          toTxt: c.to_text,
          toId: c.to_id,
          toLanguage: c.to_language,
          toTokens: c.to_tokens,
          repetition: false,
          fromLanguageCode: c.from_language_code,
          toLanguageCode: c.to_language_code,
          hint: c.hint,
          explanation: c.explanation
        })))
        setLoading(false)
      }
      catch (e){
        setErrorMessage(String(e))
        setLoading(false)
      }
    }
    getQuizCards()
  }, [sourceTargetLanguage])

  return (
    <>
      <h2>
          Grammar quiz: exercise your grammar with sentences from Tatoeba
      </h2>
      {errorMessage ?
        <div className="ui negative message">
          <div className="header">Something went wrong :(</div>
          <p>Computers are unrealiable, aren't they?</p>
          <p>Error description: {errorMessage}</p>
        </div>
      :
        null
      }
      {loading && (!errorMessage)?
          <div className="ui large active inline centered text loader">Loading sentences...</div>
      :
        null
      }
      {(sourceTargetLanguage) ? null :
        <div className="ui segment">
          <LanguageSelector
            onSelected={(src, tgt, cefrLevels) => {
              setLoading(true)
              setSourceTargetLanguage({src, tgt, cefrLevels})}}
            loggedIn={props.loggedIn}
          />
          {props.loggedIn ?
            null
          :
            <Link to="/login">
              <div className="ui warning message">
                <div className="header">You are not logged in</div>
                <p>Log in to be able to save your progress and take notes.</p>
              </div>
            </Link>
          }
        </div>
      }
      {quizCards ?
        <Quiz
          cards={quizCards}
          loggedIn={props.loggedIn}/>
        : null
      }
    </>
  )
}

export default Study
