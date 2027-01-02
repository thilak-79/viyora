import { useState } from 'react'
import { LogOut } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/context/AuthContext'

export function AccountControl() {
  const { mode, session, signOut, notice } = useAuth()
  const [pending, setPending] = useState(false)
  if (mode !== 'supabase' || !session) return null

  const handleSignOut = async () => {
    if (pending) return
    setPending(true)
    try {
      await signOut()
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="relative flex items-center justify-end gap-2">
      <span className="hidden max-w-44 truncate text-xs text-muted-foreground lg:block" title={session.user.email}>
        {session.user.email ?? 'Signed in'}
      </span>
      <Button type="button" variant="outline" size="sm" disabled={pending} onClick={handleSignOut}>
        <LogOut className="mr-1.5 h-4 w-4" />
        {pending ? 'Signing out...' : 'Sign out'}
      </Button>
      {notice && <p role="alert" className="absolute right-0 top-full mt-2 w-60 rounded-md border border-border bg-card p-2 text-xs text-destructive shadow">{notice}</p>}
    </div>
  )
}
