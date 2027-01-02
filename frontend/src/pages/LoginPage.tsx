import { useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/context/AuthContext'

export function LoginPage() {
  const { signIn, notice } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (pending || !email.trim() || !password) return
    setError(null)
    setPending(true)
    try {
      await signIn(email, password)
    } catch {
      setError('Unable to sign in. Check your email, password and connection.')
    } finally {
      setPassword('')
      setPending(false)
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-background p-5">
      <Card className="w-full max-w-md">
        <CardHeader className="space-y-2">
          <span className="text-sm font-semibold text-primary">Viyora</span>
          <CardTitle className="text-2xl">Sign in to your workspace</CardTitle>
          <CardDescription>Use your Viyora account to access saved business assessments.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={submit}>
            <div className="space-y-2">
              <Label htmlFor="email">Email address</Label>
              <Input id="email" type="email" autoComplete="username" required
                value={email} onChange={(event) => setEmail(event.target.value)} disabled={pending} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" autoComplete="current-password" required
                value={password} onChange={(event) => setPassword(event.target.value)} disabled={pending} />
            </div>
            {(error || notice) && (
              <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
                {error ?? notice}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={pending || !email.trim() || !password}>
              {pending ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}
