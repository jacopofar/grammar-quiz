import axios from 'axios'
import { useEffect, useState } from 'react'
import { Link, HashRouter as Router, Route, Routes } from 'react-router-dom'

import Attribution from './Attribution'
import Faq from './Faq'
import Login from './Login'
import MyProfile from './MyProfile'
import Register from './Register'
import Study from './Study'
import { MenuDropdown } from './ui'


function App() {
  // user state: undefined when unknown, otherwise loggedIn set to true or false
  const [loggedInUser, setLoggedInUser] = useState<{loggedIn: boolean, name?: string}>()

  // check whether the user is logged in, and the name
  useEffect(() => {
    async function getMyIdentity() {
      try {
        const identity = (await axios.get('/login/whoami')).data
        if (!identity.authenticated){
          setLoggedInUser({loggedIn: false})
        }
        else {
          setLoggedInUser({loggedIn: true, name: identity.name})
        }
      }
      catch {
        setLoggedInUser({loggedIn: false})
      }
    }
    getMyIdentity()
  }, [])

  return (
    <Router>
      <nav className="ui fixed top inverted menu">
        <div className="ui container">
          <div className="header item">
            <a href="./">Grammar quiz</a>
          </div>
          <MenuDropdown label='Menu'>
            {loggedInUser?.loggedIn ?
            <>
              <button
                className="ui red button"
                role="menuitem"
                onClick={() => {
                  axios.post('/login/logout').then(() =>{ window.location.href='./'})}
                }
              >
                logout {loggedInUser.name}
              </button>
              <div className="item" role="none"><Link to="/my-profile" role="menuitem"><h3>My profile</h3></Link></div>
            </>
             :
             null}
             <div className="divider" role="separator" />
             <div className="item" role="none"><Link to="/faq" role="menuitem"><h3>FAQ</h3></Link></div>
            </MenuDropdown>
        </div>
      </nav>
    <div className="ui padded grid">
      <div className="computer only two wide computer column"></div>
      <div className="twelve wide computer sixteen wide mobile twelve wide tablet column">

          <Routes>
            <Route path="/login" element={<Login/>} />
            <Route path="/register" element={<Register/>} />
            <Route path="/faq" element={<Faq/>} />
            <Route path="/my-profile" element={<MyProfile/>} />
            <Route
              path="/"
              element={loggedInUser ?
                <Study loggedIn={loggedInUser.loggedIn} />
                :
                <p>Loading...</p>
              }
            />
          </Routes>
      </div>
      <div className="computer only two wide computer column"></div>
      </div>
      <Attribution />
    </Router>
  )
}

export default App
