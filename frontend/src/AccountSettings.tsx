import axios from 'axios'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Modal } from './ui'

interface Props {
  username: string
  hasPassword: boolean
}

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error) && error.response?.data?.error) {
    return error.response.data.error
  }
  return 'Something went wrong'
}

function AccountSettings(props: Props) {
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [passwordSubmitting, setPasswordSubmitting] = useState(false)
  const [deleteModalOpen, setDeleteModalOpen] = useState(false)
  const [confirmUsername, setConfirmUsername] = useState('')
  const [deleteError, setDeleteError] = useState('')

  const changePassword = async (e: FormEvent) => {
    e.preventDefault()
    if (newPassword !== confirmPassword) {
      setPasswordError('The new passwords do not match')
      return
    }
    setPasswordError('')
    setPasswordSubmitting(true)
    try {
      await axios.post('/account/password', {
        current_password: currentPassword,
        new_password: newPassword,
      })
      window.location.href = './#/login'
    }
    catch (error) {
      setPasswordError(errorMessage(error))
    }
    finally {
      setPasswordSubmitting(false)
    }
  }

  const deleteAccount = async (e: FormEvent) => {
    e.preventDefault()
    if (confirmUsername !== props.username) {
      setDeleteError('Username confirmation does not match')
      return
    }
    setDeleteError('')
    try {
      await axios.post('/account/delete', {
        confirm_username: confirmUsername,
      })
      window.location.href = './'
    }
    catch (error) {
      setDeleteError(errorMessage(error))
    }
  }

  return (
    <>
      <h3>Change password</h3>
      {props.hasPassword ?
        <form className="ui form" onSubmit={changePassword}>
          <div className="field">
            <label htmlFor="current-password">Current password</label>
            <input
              id="current-password"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="new-password">New password</label>
            <input
              id="new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="confirm-new-password">Confirm new password</label>
            <input
              id="confirm-new-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </div>
          {passwordError ?
            <div className="ui red prompt label">{passwordError}</div>
          :
            null
          }
          <button className="ui primary button" type="submit" disabled={passwordSubmitting}>
            Change password
          </button>
        </form>
      :
        <p>This account signs in with an external provider and has no password to change.</p>
      }

      <h3>Delete account</h3>
      <div className="ui red segment">
        <p>
          Deleting your account permanently removes your login, linked sign-in providers, notes,
          reported issues, review history, and study progress. This cannot be undone.
        </p>
        <button
          className="ui red button"
          type="button"
          onClick={() => setDeleteModalOpen(true)}
        >
          Delete account...
        </button>
      </div>
      <Modal
        open={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        header="Delete account permanently?"
      >
        <p>
          Deleting your account permanently removes your login, linked sign-in providers, notes,
          reported issues, review history, and study progress. This cannot be undone.
        </p>
        <form className="ui form" onSubmit={deleteAccount}>
          <div className="field">
            <label htmlFor="confirm-username">Type your username to confirm</label>
            <input
              id="confirm-username"
              type="text"
              value={confirmUsername}
              onChange={(e) => setConfirmUsername(e.target.value)}
            />
          </div>
          {deleteError ?
            <div className="ui red prompt label">{deleteError}</div>
          :
            null
          }
          <div className="sso-buttons">
            <button
              className="ui red button"
              type="submit"
              disabled={confirmUsername !== props.username}
            >
              Delete account permanently
            </button>
            <button
              className="ui button"
              type="button"
              onClick={() => setDeleteModalOpen(false)}
            >
              Cancel
            </button>
          </div>
        </form>
      </Modal>
    </>
  )
}

export default AccountSettings
