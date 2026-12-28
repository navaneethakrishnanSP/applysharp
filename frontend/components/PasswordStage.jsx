import { useState } from 'react'
import { login } from '../lib/api'
import { Card, GoldButton } from './ui'

export default function PasswordStage({ onSuccess }) {
  const [pwd, setPwd] = useState('')
  const [error, setError] = useState('')
  const [show, setShow] = useState(false)

  const [busy, setBusy] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!pwd.trim()) { setError('Enter the access password.'); return }
    setBusy(true)
    try {
      await login(pwd.trim())
      onSuccess(pwd.trim())
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="w-full max-w-md animate-fade-up">
        {/* Logo */}
        <div className="text-center mb-10">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-gold/10 border border-gold/20 mb-4">
            <svg className="w-7 h-7 text-gold" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          </div>
          <h1 className="font-display text-3xl text-bright">ApplySharp</h1>
          <p className="text-ghost text-sm mt-2 font-sans">Tailors your CV to a job without inventing anything.</p>
        </div>

        <Card>
          <form onSubmit={handleSubmit}>
            <label htmlFor="password" className="block text-sm text-ghost mb-2">Access password</label>
            <div className="relative mb-4">
              <input
                id="password"
                type={show ? 'text' : 'password'}
                value={pwd}
                onChange={(e) => { setPwd(e.target.value); setError('') }}
                placeholder="Enter password..."
                className="w-full bg-ink border border-border rounded-lg px-4 py-3 text-bright font-mono text-sm focus:outline-none focus:border-gold/50 pr-12"
              />
              <button type="button" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow(!show)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ghost">
                {show ? (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
                  </svg>
                ) : (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                  </svg>
                )}
              </button>
            </div>
            {error && <p role="alert" className="text-danger text-xs mb-3 font-mono">{error}</p>}
            <GoldButton type="submit" loading={busy} className="w-full">Continue</GoldButton>
          </form>
        </Card>

      </div>
    </div>
  )
}
