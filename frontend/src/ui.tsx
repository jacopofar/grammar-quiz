import { ReactNode, useEffect, useRef, useState } from 'react'

export function Icon({ name }: { name: string }) {
  return <i className={`${name} icon`} aria-hidden="true" />
}

interface ModalProps {
  open: boolean
  onClose: () => void
  header: ReactNode
  children: ReactNode
}

export function Modal(props: ModalProps) {
  useEffect(() => {
    if (!props.open) {
      return
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        props.onClose()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [props.open, props.onClose])

  if (!props.open) {
    return null
  }

  return (
    <div
      className="ui top aligned page modals dimmer transition visible active"
      style={{ display: 'flex' }}
      onClick={props.onClose}
    >
      <div
        className="ui large modal transition visible active"
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="header">{props.header}</div>
        <div className="content">{props.children}</div>
      </div>
    </div>
  )
}

interface MenuDropdownProps {
  label: string
  children: ReactNode
}

export function MenuDropdown(props: MenuDropdownProps) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) {
      return
    }
    const onDocumentClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
      }
    }
    document.addEventListener('click', onDocumentClick)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('click', onDocumentClick)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  return (
    <div
      className={`ui simple dropdown item${open ? ' active visible' : ''}`}
      ref={ref}
      onClick={() => setOpen(!open)}
    >
      <span className="text">{props.label}</span>
      <Icon name="dropdown" />
      {open &&
        <div
          className="menu transition visible blackeddropdown"
          onClick={(e) => {
            e.stopPropagation()
            setOpen(false)
          }}
        >
          {props.children}
        </div>
      }
    </div>
  )
}
