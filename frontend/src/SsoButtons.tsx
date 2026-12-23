import axios from 'axios'
import { useEffect, useState } from 'react'

interface Providers {
  google: boolean
  discord: boolean
}

interface Props {
  disabled?: boolean
}

function SsoButtons(props: Props) {
  const [providers, setProviders] = useState<Providers>({
    google: false,
    discord: false,
  })

  useEffect(() => {
    let cancelled = false
    axios.get('/login/providers')
      .then(({ data }) => {
        if (!cancelled) {
          setProviders({
            google: Boolean(data.google),
            discord: Boolean(data.discord),
          })
        }
      })
      .catch(() => {
        // Keep all SSO buttons disabled if provider availability is unknown.
      })
    return () => {
      cancelled = true
    }
  }, [])

  const disabled = Boolean(props.disabled)

  return (
    <div className="sso-buttons">
      <button
        className="ui red button"
        type='button'
        disabled={disabled || !providers.google}
        title={providers.google ? undefined : 'Google login is not configured on this server'}
        onClick={() => {window.location.href='../login/googlelogin'}}
      >
        Use your Google account
      </button>
      <button
        className="ui discord button"
        type='button'
        disabled={disabled || !providers.discord}
        title={providers.discord ? undefined : 'Discord login is not configured on this server'}
        onClick={() => {window.location.href='../login/discordlogin'}}
      >
        Use your Discord account
      </button>
    </div>
  )
}

export default SsoButtons
