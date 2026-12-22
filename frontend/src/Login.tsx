import axios from 'axios'
import { useState } from 'react'
import { Link } from 'react-router-dom'

function Login() {
  const [username, setUsername] = useState<string>('')
  const [password, setPassword] = useState<string>('')
  const [errorMsg, setErrorMsg] = useState<string>('')

  const logIn = async () => {
    try {
      await axios.post('/login', {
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
      <Link to="/register"><h3>New user? Register</h3></Link>
      <div className="ui segment">
        <form
          className="ui form"
          onSubmit={(e) => {
            e.preventDefault()
            logIn()
          }}
        >
          <div className="equal width fields">
            <div className="field">
              <label>Username</label>
              <input type='text' onChange={(e) => {setUsername(e.target.value)}} />
            </div>
            <div className="field">
              <label>Password</label>
              <input type='password' onChange={(e) => {setPassword(e.target.value)}} />
            </div>
          </div>
          <button className="ui primary button" type='submit'>Log in</button>
          {errorMsg ?
            <div className="ui red prompt label">
              {errorMsg}
            </div>
            :
            null}
      </form>
      <div className="ui horizontal divider">Or</div>
      <button
        className="ui red button"
        type='button'
        onClick={() => {window.location.href='/login/googlelogin'}}
      >
        Use your Google account
      </button>
      </div>
    </div>
  )
}

export default Login
