import axios from 'axios'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import 'semantic-ui-css/semantic.min.css'

// The frontend is served under /app/ and the API lives one level above it.
// A relative base keeps API calls working under any reverse-proxy prefix.
axios.defaults.baseURL = '../'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
)
