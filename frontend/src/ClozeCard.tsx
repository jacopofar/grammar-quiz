import { useState } from 'react'
import update from 'immutability-helper';

import { Card } from './Quiz'
import CardIssueReport from './CardIssueReport'
import { Icon, Modal } from './ui'
import './ClozeCard.css'

/**
 * Extract the answer part from a Cloze.
 * E.g. from '{{c1::Paris}}' gets 'Paris'
 * from '{{c1:halten:halt}}' gets 'halt'
*/
const answerFromCloze = (cloze: string) => {
  const match = cloze.match(/^\{\{c\d+:.*:(.+)\}\}$/)
  if (!match) {
    throw Error(`Invalid cloze ${cloze}`)
  }
  else {
    return match[1]
  }
}

/**
 * Extract the hint part from a Cloze.
 * E.g. from '{{c1::Paris}}' gets ''
 * from '{{c1:halten:halt}}' gets 'halten'
*/
const hintFromCloze = (cloze: string) => {
  const match = cloze.match(/^\{\{c\d+:(.*):.+\}\}$/)
  if (!match) {
    throw Error(`Invalid cloze ${cloze}`)
  }
  else {
    return match[1]
  }
}

/**
 * Tells whether an answer is OK.
 * It performs some checks on the punctuation and spaces and tolerates empty clozes.
*/
const isAnswerOK = (expected: string, answer: string) => {
  // tolerate an extra punctuation mark
  if (/['.,?!;。、？！ ]/.test(expected.slice(-1))) {
    expected = expected.slice(0, -1)
  }
  if (/['.,?!;。、？！ ]/.test(answer.slice(-1))) {
    answer = answer.slice(0, -1)
  }
  if (answer === expected) {
    return true
  }
  // tolerate empty cloze as space
  if (expected === '-' && (answer === '' || answer === ' ')) {
    return true
  }
  return false
}

interface ClozeFieldProps {
  clozeContent: string
  showCorrect: boolean
  onAnswer: (answer: string) => void
  autoFocus: boolean
  hintDirection: 'left' | 'right'
}


function ClozeField(props: ClozeFieldProps) {
  const [answer, setAnswer] = useState<string>('')
  const expectedAnswer = answerFromCloze(props.clozeContent)
  const hint = hintFromCloze(props.clozeContent)
  return (
    <span>
      <span className="ui labeled input clozefield">
        {hint ?
          <label className="ui basic label">({hint})</label>
          :
          null
        }
        <input
          type="text"
          autoFocus={props.autoFocus}
          autoCapitalize="off"
          autoComplete="off"
          autoCorrect="off"
          onChange={(e) => {
              props.onAnswer(e.target.value)
              setAnswer(e.target.value)
            }}
        />
      </span>
      {props.showCorrect &&
        <>{(isAnswerOK(expectedAnswer, answer) ?
          <label className={`ui basic green ${props.hintDirection} pointing label`}><Icon name='check' /></label>
        :
          <label className={`ui basic red ${props.hintDirection} pointing label`}>{expectedAnswer}<span> </span></label>
          )}
        </>
      }
      </span>
  )
}

interface CardProps {
  card: Card
  loggedIn: boolean
  onAnswer: (expected: string[], given: string [], allCorrect: boolean) => void
  onNextCard: () => void
  onTrouble: (card: Card, issueType: string, issueDescription: string) => void
  onNoteTaking: (card: Card, hint: string, explanation: string) => void
}

function ClozeCard(props: CardProps) {
  // clozes are derived synchronously so raw cloze markup is never rendered
  const clozes = props.card.toTokens.filter(t => t.startsWith('{{'))
  // answers given to the current card
  const [answers, setAnswers] = useState<string[]>(() => clozes.map(() => ''))
  // whether answers should be shown
  const [showAnswers, setShowAnswers] = useState<boolean>(false)
  // whether the user is seeing the modal for issue reporting
  const [inIssueModal, setInIssueModal] = useState<boolean>(false)
  // free-form hint and explanations note an user can store
  const [freeExplanation, setFreeExplanation] = useState<string>(
    props.card.explanation || '')
  const [freeHint, setFreeHint] = useState<string>(props.card.hint || '')
  const [stateCard, setStateCard] = useState(props.card)

  if (stateCard !== props.card) {
    // reset all per-card state before the new card is committed to the DOM
    setStateCard(props.card)
    setAnswers(clozes.map(() => ''))
    setShowAnswers(false)
    setInIssueModal(false)
    setFreeHint(props.card.hint || '')
    setFreeExplanation(props.card.explanation || '')
  }

  /**
   * Called when the form is submitted. This has two cases:
   *
   * * if the user was inserting the answers, they are sent to the server and the correct results are shown.
   * * if the correct results were already being shown, the notes (if any) are stored and props.onNextCard() is called.
   *
   * This is in the same forum allowing it to react to Enter key or the equivalent on mobile
   *
  */
  const nextAction = () => {
    if (showAnswers) {
      if (freeExplanation || freeHint) {
        props.onNoteTaking(props.card, freeHint, freeExplanation)
      }
      props.onNextCard()
    }
    else {
      setShowAnswers(true)
      props.onAnswer(clozes.map(answerFromCloze), answers, answers.filter((a, i) => {
        return !isAnswerOK(answerFromCloze(clozes[i]), a)
      }).length === 0)
    }
  }

  /**
   * Returns the appropriate direction for the text with the given ISO language code.
   * This should be used for the whole UI element.
  */
  const textDirection = (lang: string) => {
    if ([
      "ara", "arq","heb", "arz", "uig", "pes", "acm", "urd", "yid", "pnb", "oar",
      "ary", "aii", "afb", "pus", "snd", "div", "otk", "tmr", "syc", "phn", "jpa"
      ].includes(lang)){
        return 'rtl'
      }
      else{
        return 'ltr'
      }
  }

  return (
    <div>
      <div className="ui segment">
        <div className="ui horizontal divider">{props.card.fromLanguage}</div>
        <h4 className="ui medium header" dir={textDirection(props.card.fromLanguageCode)}>{props.card.fromTxt}</h4>
        <div className="ui horizontal divider">{props.card.toLanguage}</div>
        <form
          className="ui form"
          onSubmit={(e) => {
            e.preventDefault()
            nextAction()
          }}
          dir={textDirection(props.card.toLanguageCode)}
        >
          {props.card.hint ?
            <p><strong>Hint:</strong>{props.card.hint}</p>
            :
            null
          }
          <h4 className="ui medium header">{props.card.toTokens.map((e, i) => {
            const idx=clozes.indexOf(e)
            if (idx !== -1) {
              return <ClozeField
                  autoFocus={idx === 0}
                  key={`${props.card.toId}-${idx}-c`}
                  clozeContent={e}
                  showCorrect={showAnswers}
                  onAnswer={(ans) => setAnswers(update(answers, {[idx]: {$set: ans}}))}
                  hintDirection={textDirection(props.card.toLanguageCode) === 'rtl' ? 'right' : 'left'}
                />
            }
            else {
              return <span key={`${props.card.toId}-${i}-t`}>{e}</span>
            }
          })}
          </h4>
          {showAnswers ?
            <>
              {props.card.explanation ?
                <p><strong>Explanation:</strong>{props.card.explanation}</p>
              :
                null
              }
              <button className="ui primary button" type='submit'>Next card<Icon name='angle right'/></button>
              <button
                className="ui red labeled icon button"
                type='button'
                onClick={() => setInIssueModal(true)}
              >
                <Icon name='warning sign' />
                Report issue
              </button>
            </>
          :
            <button className="ui positive button" type='submit'><Icon name='check' />Submit</button>
          }
        </form>
        {props.loggedIn ?
          null
        :
          <label className="ui label">Log in to write annotations on a card. It's free!</label>
        }
        {showAnswers && props.loggedIn ?
          <div className="ui form">
            <div className="field">
              <label>You can write yourself an hint to be shown next time with the question</label>
              <textarea
                placeholder="Hint..."
                value={freeHint}
                onChange={(e) => {setFreeHint(e.target.value)}}
              />
            </div>
            <div className="field">
              <label>You may write yourself a note about this sentence to be shown next time after you answer</label>
              <textarea
                placeholder="Explanation..."
                value={freeExplanation}
                onChange={(e) => {setFreeExplanation(e.target.value)}}
              />
            </div>
          </div>
        :
        null
        }
      </div>
      <Modal
        open={inIssueModal}
        onClose={() => setInIssueModal(false)}
        header="Report a problem with the sentence"
      >
        <CardIssueReport
          card={props.card}
          onReportDone={(type?: string, description?: string) => {
            if(typeof type === 'undefined') {
              setInIssueModal(false)
            }
            else{
              props.onTrouble(props.card, type, description || '')
              setInIssueModal(false)
            }
          }}
        />
      </Modal>
    </div>
  )
}

export default ClozeCard
export { isAnswerOK, answerFromCloze, hintFromCloze }
