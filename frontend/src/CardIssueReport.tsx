import { useState } from 'react'
import { Card } from './Quiz'
import { textDirection } from './textDirection'

interface Props {
  card: Card
  onReportDone: (type?: string, description?: string) => void
}

const issueTypes = [
  {text: 'Wrong answer', value: 'WRONG'},
  {text: 'Multiple valid answers', value: 'MULTI'},
  {text: 'Other', value: 'OTHER'}
]

function CardIssueReport(props: Props) {
  const [issueType, setIssueType] = useState<string>()
  const [issueDescription, setIssueDescription] = useState<string>()

  return (
    <>
      <p>Ops! What's the problem with this question?</p>
      <p>From {props.card.fromLanguage}:</p>
      <p dir={textDirection(props.card.fromLanguageCode)}>{props.card.fromTxt}</p>
      <p>To {props.card.toLanguage}:</p>
      <p dir={textDirection(props.card.toLanguageCode)}>{props.card.toTxt}</p>
      <form
        className="ui form"
        onSubmit={(e) => {
          e.preventDefault()
          props.onReportDone(issueType, issueDescription)
        }}
      >
        <div className="field">
          <label htmlFor="issue-type">Problem type</label>
          <select
            id="issue-type"
            value={issueType || ''}
            onChange={(e) => setIssueType(e.target.value)}
          >
            <option value="">Choose problem type</option>
            {issueTypes.map((e, i) => (
              <option key={i} value={e.value}>{e.text}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="issue-description">Description</label>
          <textarea
            id="issue-description"
            dir="auto"
            placeholder="what's up?"
            onChange={(e) => setIssueDescription(e.target.value)}
          />
        </div>
        <p>You will not get again this sentence, thanks for helping!</p>
        <button className="ui primary button" type='submit'>Report issue</button>
        <button
          className="ui secondary button"
          type='button'
          onClick={() => props.onReportDone()}
        >Cancel</button>
      </form>
      </>
  )
}

export default CardIssueReport
