import '@testing-library/jest-dom/vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { ProfileProvider, useProfile } from '@/context/ProfileContext'

function Snapshot() {
  const { runId, setRunId } = useProfile()
  return <button onClick={() => setRunId('run-a')}>{runId ?? 'no run'}</button>
}

afterEach(() => {
  cleanup()
  window.localStorage.removeItem('viyora_run_id:a')
  window.localStorage.removeItem('viyora_run_id:b')
})

it('keeps saved run references separate when different users share one browser', () => {
  const workspace = (owner: string) => (
    <ProfileProvider key={owner} owner={owner}><Snapshot /></ProfileProvider>
  )
  const { rerender } = render(workspace('a'))
  fireEvent.click(screen.getByRole('button', { name: 'no run' }))
  expect(screen.getByText('run-a')).toBeInTheDocument()
  rerender(workspace('b'))
  expect(screen.getByText('no run')).toBeInTheDocument()
  rerender(workspace('a'))
  expect(screen.getByText('run-a')).toBeInTheDocument()
})
