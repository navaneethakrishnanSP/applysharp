import { useEffect, useState } from 'react'

const STEPS = ['Reading your CV', 'Researching the company and role', 'Comparing your CV with the job', 'Preparing your questions']

export default function AnalyzingStage({ research }) {
  const steps = research ? STEPS : STEPS.filter((_, i) => i !== 1)
  const [step, setStep] = useState(0)
  useEffect(() => {
    const interval = setInterval(() => {
      setStep(s => Math.min(s + 1, steps.length - 1))
    }, 4000)
    return () => clearInterval(interval)
  }, [steps.length])

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="text-center max-w-md">
        <div className="relative inline-flex items-center justify-center mb-8">
          <div className="w-20 h-20 rounded-full bg-gold/10 border border-gold/20 flex items-center justify-center">
            <svg className="w-9 h-9 text-gold animate-pulse-slow" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
            </svg>
          </div>
          <div className="absolute inset-0 rounded-full border border-gold/20 ping-slow" />
        </div>
        <h2 className="font-display text-2xl text-bright mb-2">Analysing your application</h2>
        <p className="text-ghost text-sm mb-8">Usually under a minute. It can take a few minutes when the AI service is busy.</p>
        <div className="space-y-2 text-left">
          {steps.map((s, i) => (
            <div key={i} className={`flex items-center gap-3 transition-all duration-500 ${i <= step ? 'opacity-100' : 'opacity-20'}`}>
              <div className={`w-4 h-4 rounded-full border flex items-center justify-center shrink-0 ${i < step ? 'bg-success border-success' : i === step ? 'border-gold' : 'border-border'}`}>
                {i < step && <svg className="w-2.5 h-2.5 text-ink" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" /></svg>}
                {i === step && <div className="w-1.5 h-1.5 rounded-full bg-gold animate-pulse" />}
              </div>
              <span className={`text-xs font-mono ${i === step ? 'text-gold' : i < step ? 'text-ghost' : 'text-muted'}`}>{s}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
