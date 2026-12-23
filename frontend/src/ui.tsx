import { ReactNode, useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent as ReactKeyboardEvent } from 'react'

export function Icon({ name }: { name: string }) {
  return <i className={`${name} icon`} aria-hidden="true" />
}

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ')

function focusableElements(container: HTMLElement | null): HTMLElement[] {
  if (!container) {
    return []
  }
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
    element => !element.hasAttribute('disabled') && element.getAttribute('aria-hidden') !== 'true'
  )
}

interface ModalProps {
  open: boolean
  onClose: () => void
  header: ReactNode
  children: ReactNode
}

export function Modal(props: ModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null)
  const onCloseRef = useRef(props.onClose)
  const titleId = useId()
  const previousFocusRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    onCloseRef.current = props.onClose
  }, [props.onClose])

  useEffect(() => {
    if (!props.open) {
      return
    }
    previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const dialog = dialogRef.current
    const focusable = focusableElements(dialog)
    if (focusable.length > 0) {
      focusable[0].focus()
    }
    else {
      dialog?.focus()
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        event.stopPropagation()
        onCloseRef.current()
        return
      }
      if (event.key !== 'Tab') {
        return
      }
      const currentDialog = dialogRef.current
      const focusable = focusableElements(currentDialog)
      if (focusable.length === 0) {
        event.preventDefault()
        currentDialog?.focus()
        return
      }
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey) {
        if (document.activeElement === first || !currentDialog?.contains(document.activeElement)) {
          event.preventDefault()
          last.focus()
        }
      }
      else if (document.activeElement === last || !currentDialog?.contains(document.activeElement)) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      const previous = previousFocusRef.current
      if (previous && document.contains(previous)) {
        previous.focus()
      }
    }
  }, [props.open])

  if (!props.open) {
    return null
  }

  return (
    <div
      className="ui top aligned page modals dimmer transition visible active"
      style={{ display: 'flex' }}
      role="presentation"
      onClick={props.onClose}
    >
      <div
        ref={dialogRef}
        className="ui large modal transition visible active"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="header" id={titleId}>{props.header}</div>
        <div className="content">{props.children}</div>
      </div>
    </div>
  )
}

interface MenuDropdownProps {
  label: string
  children: ReactNode
}

function menuItems(menu: HTMLElement | null): HTMLElement[] {
  if (!menu) {
    return []
  }
  return Array.from(
    new Set(menu.querySelectorAll<HTMLElement>('[role="menuitem"], button:not([disabled]), a[href]'))
  ).filter(item => !item.hasAttribute('disabled'))
}

export function MenuDropdown(props: MenuDropdownProps) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const focusOnOpenRef = useRef<'first' | 'last'>('first')
  const menuId = useId()
  const triggerId = useId()

  const openMenu = (focusTarget: 'first' | 'last' = 'first') => {
    focusOnOpenRef.current = focusTarget
    setOpen(true)
  }

  useEffect(() => {
    if (!open) {
      return
    }
    const items = menuItems(menuRef.current)
    if (items.length > 0) {
      items[focusOnOpenRef.current === 'last' ? items.length - 1 : 0].focus()
    }
    else {
      menuRef.current?.focus()
    }
    const onDocumentClick = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('click', onDocumentClick)
    return () => document.removeEventListener('click', onDocumentClick)
  }, [open])

  const onTriggerKeyDown = (event: ReactKeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      openMenu(event.key === 'ArrowUp' ? 'last' : 'first')
    }
    else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      if (open) {
        setOpen(false)
      }
      else {
        openMenu('first')
      }
    }
    else if (event.key === 'Escape' && open) {
      event.preventDefault()
      setOpen(false)
    }
  }

  const onMenuKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    const items = menuItems(menuRef.current)
    if (event.key === 'Escape') {
      event.preventDefault()
      event.stopPropagation()
      setOpen(false)
      triggerRef.current?.focus()
      return
    }
    if (event.key === 'Tab') {
      setOpen(false)
      return
    }
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key) || items.length === 0) {
      return
    }
    event.preventDefault()
    const currentIndex = items.indexOf(document.activeElement as HTMLElement)
    let nextIndex = 0
    if (event.key === 'End') {
      nextIndex = items.length - 1
    }
    else if (event.key === 'ArrowDown') {
      nextIndex = currentIndex === -1 ? 0 : (currentIndex + 1) % items.length
    }
    else if (event.key === 'ArrowUp') {
      nextIndex = currentIndex <= 0 ? items.length - 1 : currentIndex - 1
    }
    else if (event.key === 'Home') {
      nextIndex = 0
    }
    items[nextIndex].focus()
  }

  return (
    <div
      className={`ui simple dropdown item${open ? ' active visible' : ''}`}
      ref={rootRef}
    >
      <button
        id={triggerId}
        ref={triggerRef}
        type="button"
        className="menu-dropdown-trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => {
          if (open) {
            setOpen(false)
          }
          else {
            openMenu('first')
          }
        }}
        onKeyDown={onTriggerKeyDown}
      >
        <span className="text">{props.label}</span>
        <Icon name="dropdown" />
      </button>
      {open &&
        <div
          id={menuId}
          ref={menuRef}
          className="menu transition visible blackeddropdown"
          role="menu"
          aria-labelledby={triggerId}
          tabIndex={-1}
          onKeyDown={onMenuKeyDown}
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
