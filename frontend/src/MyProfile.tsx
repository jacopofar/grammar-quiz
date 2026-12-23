import { useEffect, useState } from 'react'
import axios from 'axios'

import AccountSettings from './AccountSettings'

type DayRevision = {
  day: string
  correct: number
  total: number
}

function MyProfile() {
  const [loggedInUser, setLoggedInUser] = useState<{name: string, id: number, has_password: boolean}>()
  const [revisions, setRevisions] = useState<DayRevision[]>([])

  // check whether the user is logged in, and the name
  useEffect(() => {
    async function getMyProfile() {
      const identity = (await axios.get('/login/whoami')).data
      setLoggedInUser({name: identity.name, id: identity.id, has_password: identity.has_password})
    }
    async function getMyRevlogData() {
      const revLog = (await axios.get('/my_revision_stats')).data
      setRevisions(revLog.map((r: any) => ({
        day: r.day,
        correct: r.correct,
        total: r.total
      })))
    }
    getMyProfile()
    getMyRevlogData()
  }, [])

  const totalAnswers = revisions.reduce((acc, cur) => acc + cur.total, 0)
  const totalCorrect = revisions.reduce((acc, cur) => acc + cur.correct, 0)

  return (
    <div className="ui segment">
      <h3>Your account</h3>
      <p>Your username is <strong>{loggedInUser?.name}</strong> and your internal id is <strong>{loggedInUser?.id}</strong></p>
      <h3>Your study activity</h3>
      <p>So far you gave <strong>{totalAnswers}</strong> answers.</p>
      <p>Of these, <strong>{totalCorrect}</strong> were correct.</p>
      <h3>Download</h3>
      <p>You can always download your data, useful for example if you want to extract statistics</p>
      <p>Every sentence is included for your ease, but you can get the full data from the included Tatoeba IDs</p>
      <p><a href="../download/revision_logs.zip" download>Download all your review data as a ZIP archive (JSONL + README)</a></p>
      {loggedInUser ?
        <AccountSettings
          username={loggedInUser.name}
          hasPassword={loggedInUser.has_password}
        />
      :
        null
      }
    </div>
  )
}

export default MyProfile
