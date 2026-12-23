import { useState } from 'react'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import { MenuDropdown, Modal } from './ui'

afterEach(cleanup)

function ModalHarness() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>Open modal</button>
      <Modal open={open} onClose={() => setOpen(false)} header="Test modal">
        <button type="button">First action</button>
        <button type="button">Last action</button>
      </Modal>
    </>
  )
}

test('modal traps focus, labels itself, closes with Escape, and restores focus', () => {
  render(<ModalHarness />)
  const trigger = screen.getByRole('button', { name: 'Open modal' })
  trigger.focus()
  fireEvent.click(trigger)

  const dialog = screen.getByRole('dialog', { name: 'Test modal' })
  expect(dialog).toHaveAttribute('aria-modal', 'true')
  const first = screen.getByRole('button', { name: 'First action' })
  const last = screen.getByRole('button', { name: 'Last action' })
  expect(first).toHaveFocus()

  last.focus()
  fireEvent.keyDown(document, { key: 'Tab' })
  expect(first).toHaveFocus()

  first.focus()
  fireEvent.keyDown(document, { key: 'Tab', shiftKey: true })
  expect(last).toHaveFocus()

  fireEvent.keyDown(document, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(trigger).toHaveFocus()
})

function MenuHarness() {
  return (
    <>
      <MenuDropdown label="Menu">
        <button type="button" role="menuitem">First item</button>
        <a href="#second" role="menuitem">Second item</a>
      </MenuDropdown>
      <button type="button">Outside</button>
    </>
  )
}

test('menu dropdown supports keyboard opening, navigation, and Escape', () => {
  render(<MenuHarness />)
  const trigger = screen.getByRole('button', { name: 'Menu' })
  expect(trigger).toHaveAttribute('aria-haspopup', 'menu')
  expect(trigger).toHaveAttribute('aria-expanded', 'false')

  trigger.focus()
  fireEvent.keyDown(trigger, { key: 'ArrowDown' })
  const menu = screen.getByRole('menu')
  expect(trigger).toHaveAttribute('aria-expanded', 'true')
  expect(menu).toHaveAttribute('aria-labelledby', trigger.id)
  const first = screen.getByRole('menuitem', { name: 'First item' })
  const second = screen.getByRole('menuitem', { name: 'Second item' })
  expect(first).toHaveFocus()

  fireEvent.keyDown(first, { key: 'ArrowDown' })
  expect(second).toHaveFocus()
  fireEvent.keyDown(second, { key: 'ArrowDown' })
  expect(first).toHaveFocus()
  fireEvent.keyDown(first, { key: 'ArrowUp' })
  expect(second).toHaveFocus()

  fireEvent.keyDown(second, { key: 'Escape' })
  expect(screen.queryByRole('menu')).not.toBeInTheDocument()
  expect(trigger).toHaveAttribute('aria-expanded', 'false')
  expect(trigger).toHaveFocus()
})

test('menu dropdown opens with Enter and closes on outside click', () => {
  render(<MenuHarness />)
  const trigger = screen.getByRole('button', { name: 'Menu' })
  trigger.focus()
  fireEvent.keyDown(trigger, { key: 'Enter' })
  expect(screen.getByRole('menu')).toBeInTheDocument()
  expect(screen.getByRole('menuitem', { name: 'First item' })).toHaveFocus()

  fireEvent.click(screen.getByRole('button', { name: 'Outside' }))
  expect(screen.queryByRole('menu')).not.toBeInTheDocument()
})
