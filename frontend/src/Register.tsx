import axios from 'axios'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import PrivacyNotice from './PrivacyNotice'

function Register() {
  const [acceptedPrivacy, setAcceptedPrivacy] = useState<boolean>(false)
  const [username, setUsername] = useState<string>('')
  const [password, setPassword] = useState<string>('')
  const [password2, setPassword2] = useState<string>('')
  const [errorMsg, setErrorMsg] = useState<string>('')


  const createAccount = async () => {
    try {
      await axios.post('/register_user', {
        username: username,
        password: password
      })
      // everything OK, go to the home
      window.location.href='/'
    }
    catch (error) {
      const message = axios.isAxiosError(error)
        ? error.response?.data?.error
        : undefined
      setErrorMsg(message || 'Something went wrong')
    }
  }

  return (
    <div className="ui segment">
      <Link to="/login"><h3>Already an user? Log in</h3></Link>
      <PrivacyNotice />
      <div className="ui segment">
        <form
          className="ui form"
          onSubmit={(e) => {
            e.preventDefault()
            createAccount()
          }}
        >
          <div className="equal width fields">
            <div className="field">
              <label>Username</label>
              <input type='text' onChange={(e) => {setUsername(e.target.value)}} />
            </div>
            <div className="field">
              <label>Password</label>
              <input
                type='password'
                onChange={(e) => {
                  setPassword(e.target.value)
                  if (e.target.value && (password2 !== e.target.value)) {
                    setErrorMsg('The passwords do not match')
                  }
                  else {
                    setErrorMsg('')
                  }
                }}
              />
            </div>
            <div className="field">
              <label>Confirm password</label>
              <input
                type='password'
                onChange={(e) => {
                  setPassword2(e.target.value)
                  if (e.target.value && (password !== e.target.value)) {
                    setErrorMsg('The passwords do not match')
                  }
                  else {
                    setErrorMsg('')
                  }
                }}
              />
            </div>
          </div>
          {errorMsg ?
            <div className="ui red prompt label">
              {errorMsg}
            </div>
            :
            null}
          <div className="field">
            <label>
              <input
                type='checkbox'
                checked={acceptedPrivacy}
                onChange={()=>{setAcceptedPrivacy(!acceptedPrivacy)}}
              />
              {' '}I understand and accept the privacy notice
            </label>
          </div>
          <button
            className="ui primary button"
            type='submit'
            disabled={(!acceptedPrivacy || errorMsg.length > 0)}
          >Create account</button>
      </form>
      <div className="ui horizontal divider">Or</div>
      <form className="ui form" onSubmit={(e) => e.preventDefault()}>
        <div className="field">
          <label>
            <input
              type='checkbox'
              checked={acceptedPrivacy}
              onChange={()=>{setAcceptedPrivacy(!acceptedPrivacy)}}
            />
            {' '}I understand and accept the privacy notice
          </label>
        </div>
        <button
          className="ui red button"
          type='button'
          disabled={!acceptedPrivacy}
          onClick={() => {window.location.href='/login/googlelogin'}}
        >
          Use your Google account
        </button>
      </form>
      </div>
    </div>
  )
}

export default Register
