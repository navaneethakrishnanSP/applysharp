import { useState } from 'react'
import { generate } from '../lib/api'
import { Card, GhostButton, GoldButton, Tag } from './ui'

export default function QuestionsStage({ analysisData, password, onGenerate, onBack }) {
  const [answers, setAnswers] = useState({})
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const questions = analysisData?.questions || []
  const gaps = analysisData?.gaps_found || []
  const autoFixes = analysisData?.auto_fixes || []
  const headsUp = analysisData?.heads_up_tips || []
  const aiWords = analysisData?.ai_words_detected || []
  const contradictions = analysisData?.linkedin_contradictions || []

  const coverage = analysisData?.keyword_coverage || { matched: [], missing: [] }

  const updateAnswer = (id, val) => setAnswers(a => ({ ...a, [id]: val }))

  const handleGenerate = async () => {
    setError('')
    setLoading(true)
    try {
      onGenerate(await generate(password, { session_id: analysisData.session_id, answers }))
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen pb-20">
      <header className="border-b border-border px-6 py-4 flex items-center justify-between">
        <span className="font-display text-lg text-bright">ApplySharp</span>
        <Tag color="gold">Analysis Complete</Tag>
      </header>

      <div className="max-w-3xl mx-auto px-4 pt-10 space-y-6">
        <div className="animate-fade-up">
          <p className="font-mono text-xs text-gold/70 mb-2 tracking-widest uppercase">Step 02</p>
          <h2 className="font-display text-3xl text-bright mb-2">Here is what we found</h2>
          <p className="text-ghost text-sm">Your answers are the only way new facts get into your CV. Leave a question blank if it does not apply.</p>
        </div>

        {/* Heads Up Tips */}
        {headsUp.length > 0 && (
          <Card className="animate-fade-up stagger-1 border-gold/20">
            <div className="flex items-center gap-2 mb-4">
              <svg className="w-4 h-4 text-gold" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
              </svg>
              <h3 className="text-gold text-sm font-semibold">What recruiters say</h3>
            </div>
            <div className="space-y-3">
              {headsUp.map((tip, i) => (
                <div key={i} className="bg-ink/50 rounded-lg p-4 border border-border">
                  <p className="text-light text-sm mb-2">{tip.tip}</p>
                  <div className="flex items-center justify-between gap-4 flex-wrap">
                    {tip.source_url ? (
                      <a href={tip.source_url} target="_blank" rel="noopener noreferrer"
                        className="text-xs text-info font-mono hover:underline">
                        ↗ {tip.source}
                      </a>
                    ) : (
                      <span className="text-xs text-muted font-mono">{tip.source}</span>
                    )}
                    {tip.action_taken && (
                      <Tag color="success">{tip.action_taken}</Tag>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        )}

        {coverage.matched.length + coverage.missing.length > 0 && (
          <Card>
            <p className="font-mono text-xs text-gold mb-3">
              JOB KEYWORDS IN YOUR CV ({coverage.matched.length}/{coverage.matched.length + coverage.missing.length})
            </p>
            <div className="flex flex-wrap gap-1.5">
              {coverage.matched.map(k => <Tag key={k} color="success">{k}</Tag>)}
              {coverage.missing.map(k => <Tag key={k} color="muted">{k}</Tag>)}
            </div>
          </Card>
        )}

        {/* Analysis Summary */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 animate-fade-up stagger-2">
          {gaps.length > 0 && (
            <Card>
              <p className="font-mono text-xs text-danger mb-3">GAPS DETECTED ({gaps.length})</p>
              <ul className="space-y-1.5">
                {gaps.map((g, i) => (
                  <li key={i} className="text-xs text-ghost flex items-start gap-1.5">
                    <span className="text-danger mt-0.5 shrink-0">→</span>{g}
                  </li>
                ))}
              </ul>
            </Card>
          )}
          {aiWords.length > 0 && (
            <Card>
              <p className="font-mono text-xs text-danger mb-3">CLICHÉS TO REMOVE ({aiWords.length})</p>
              <div className="flex flex-wrap gap-1.5">
                {aiWords.map((w, i) => <Tag key={i} color="danger">{w}</Tag>)}
              </div>
            </Card>
          )}
          {autoFixes.length > 0 && (
            <Card>
              <p className="font-mono text-xs text-success mb-3">WRITING FIXES ({autoFixes.length})</p>
              <ul className="space-y-1.5">
                {autoFixes.map((f, i) => (
                  <li key={i} className="text-xs text-ghost flex items-start gap-1.5">
                    <span className="text-success mt-0.5 shrink-0">✓</span>{f}
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>

        {/* LinkedIn contradictions */}
        {contradictions.length > 0 && (
          <Card className="border-danger/20 animate-fade-up stagger-2">
            <p className="font-mono text-xs text-danger mb-3">LINKEDIN VS CV MISMATCHES</p>
            {contradictions.map((c, i) => (
              <div key={i} className="text-xs text-ghost flex items-start gap-1.5">
                <span className="text-danger shrink-0">⚠</span>{c}
              </div>
            ))}
          </Card>
        )}

        {/* Questions */}
        {questions.length > 0 && (
          <Card className="animate-fade-up stagger-3">
            <p className="font-mono text-xs text-gold/70 mb-4 tracking-widest uppercase">Answer these to sharpen your CV</p>
            <div className="space-y-5">
              {questions.map((q, i) => (
                <div key={q.id}>
                  <div className="flex items-start gap-2 mb-2">
                    <span className="font-mono text-xs text-gold/50 mt-0.5 shrink-0">Q{i + 1}</span>
                    <div>
                      <p className="text-light text-sm">{q.question}</p>
                      <p className="text-muted text-xs mt-0.5">{q.context}</p>
                    </div>
                  </div>
                  <textarea
                    rows={2}
                    aria-label={q.question}
                    maxLength={3000}
                    value={answers[q.id] || ''}
                    onChange={(e) => updateAnswer(q.id, e.target.value)}
                    placeholder="Your answer (or leave blank if not applicable)..."
                    className="w-full bg-ink border border-border rounded-lg px-4 py-2.5 text-bright text-sm focus:outline-none focus:border-gold/50 placeholder:text-muted resize-none font-sans"
                  />
                </div>
              ))}
            </div>
          </Card>
        )}

        {error && (
          <div role="alert" className="bg-danger/10 border border-danger/20 rounded-lg px-4 py-3 text-danger text-sm">
            {error}
          </div>
        )}

        <div className="flex gap-4">
          {!loading && <GhostButton onClick={onBack}>Back</GhostButton>}
          <GoldButton onClick={handleGenerate} loading={loading} disabled={loading} className="flex-1 py-4 text-base">
            {loading ? 'Writing your documents...' : 'Write my CV and cover letter'}
          </GoldButton>
        </div>

        <p className="text-center text-muted text-xs font-mono">Usually a minute or two. It can take longer when the AI service is busy.</p>
      </div>
    </div>
  )
}
