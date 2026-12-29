import { useState } from 'react'
import { makeDocx } from '../lib/api'
import ChecksCard from './ChecksCard'
import { Card, GhostButton, Tag } from './ui'

export default function ResultsStage({ data, password, onRestart }) {
  const [activeTab, setActiveTab] = useState('cv-ats')
  const [copied, setCopied] = useState('')

  const output = data?.output || {}
  const checks = data.checks
  const [error, setError] = useState('')
  const changeLog = output?.change_log || []
  const linkedinTips = output?.linkedin_tips || []

  const handleCopy = async (text, key) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(key)
      setTimeout(() => setCopied(''), 2000)
    } catch {
      setError('Copying is blocked in this browser. Download the DOCX or select the text instead.')
    }
  }

  const handleDownload = async (text, tab) => {
    setError('')
    try {
      const url = URL.createObjectURL(await makeDocx(password, text, tab === 'cover' ? 'cover-letter' : 'cv'))
      const a = Object.assign(document.createElement('a'), { href: url, download: `${tab}.docx` })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (e) {
      setError(e.message)
    }
  }

  const TABS = [
    { id: 'cv-ats', label: 'CV (ATS)', icon: '📄' },
    { id: 'cv-human', label: 'CV (Polished)', icon: '✨' },
    { id: 'cover', label: 'Cover Letter', icon: '📝' },
    { id: 'linkedin', label: 'LinkedIn Tips', icon: '🔗' },
    { id: 'strategy', label: 'Strategy', icon: '🎯' },
    { id: 'changelog', label: 'Change Log', icon: '📋' },
  ]

  const tabContent = {
    'cv-ats': output?.cv_ats_version,
    'cv-human': output?.cv_human_version,
    'cover': output?.cover_letter,
  }

  return (
    <div className="min-h-screen pb-20">
      <header className="border-b border-border px-6 py-4 flex items-center justify-between sticky top-0 bg-ink/80 backdrop-blur z-10">
        <span className="font-display text-lg text-bright">ApplySharp</span>
        <div className="flex items-center gap-3">
          <Tag color="success">Complete</Tag>
          <GhostButton onClick={onRestart}>New Application</GhostButton>
        </div>
      </header>

      <div className="max-w-5xl mx-auto px-4 pt-8">
        <ChecksCard checks={checks} />
        {error && <p role="alert" className="text-danger text-sm mb-4">{error}</p>}

        {/* Tabs */}
        <div className="border-b border-border mb-6 flex gap-0 overflow-x-auto animate-fade-up stagger-1">
          {TABS.map(t => (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`px-4 py-3 text-xs font-mono whitespace-nowrap transition-colors border-b-2 ${
                activeTab === t.id
                  ? 'border-gold text-gold'
                  : 'border-transparent text-ghost hover:text-light'
              }`}
            >
              {t.icon} {t.label}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        <div className="animate-fade-up stagger-2">
          {/* Text output tabs */}
          {['cv-ats', 'cv-human', 'cover'].includes(activeTab) && tabContent[activeTab] && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <div>
                  {activeTab === 'cv-ats' && <p className="text-xs text-ghost font-mono">Plain and keyword-aligned. Use this for online application forms.</p>}
                  {activeTab === 'cv-human' && <p className="text-xs text-ghost font-mono">Smoother phrasing for a human reader. Use this when emailing someone directly.</p>}
                  {activeTab === 'cover' && <p className="text-xs text-ghost font-mono">Written for this company and role.</p>}
                </div>
                <div className="flex gap-2 shrink-0">
                <button
                  onClick={() => handleDownload(tabContent[activeTab], activeTab)}
                  className="px-3 py-1.5 bg-gold text-ink rounded-lg text-xs font-mono hover:bg-gold/90 transition-all"
                >
                  Download DOCX
                </button>
                <button
                  onClick={() => handleCopy(tabContent[activeTab], activeTab)}
                  className="flex items-center gap-2 px-3 py-1.5 bg-gold/10 border border-gold/20 rounded-lg text-gold text-xs font-mono hover:bg-gold/20 transition-all shrink-0"
                >
                  {copied === activeTab ? 'Copied' : 'Copy'}
                </button>
                </div>
              </div>
              <Card>
                <pre className="font-mono text-xs text-light whitespace-pre-wrap leading-relaxed overflow-auto max-h-[600px]">
                  {tabContent[activeTab]}
                </pre>
              </Card>
            </div>
          )}

          {/* LinkedIn Tips */}
          {activeTab === 'linkedin' && (
            <div className="space-y-4">
              <p className="text-xs text-ghost font-mono">Specific, actionable LinkedIn improvements based on this role and company.</p>
              {linkedinTips.length === 0 ? (
                <Card><p className="text-ghost text-sm">No LinkedIn tips. Add your LinkedIn PDF to get them.</p></Card>
              ) : linkedinTips.map((tip, i) => (
                <Card key={i}>
                  <div className="flex items-start justify-between gap-4 mb-3">
                    <Tag color="gold">{tip.section}</Tag>
                  </div>
                  {tip.current_issue && (
                    <div className="mb-2">
                      <p className="text-xs text-muted font-mono mb-1">CURRENT ISSUE</p>
                      <p className="text-danger text-sm">{tip.current_issue}</p>
                    </div>
                  )}
                  {tip.recommended_text && (
                    <div className="mb-2">
                      <p className="text-xs text-muted font-mono mb-1">RECOMMENDED</p>
                      <p className="text-success text-sm font-mono bg-success/5 rounded p-2">{tip.recommended_text}</p>
                    </div>
                  )}
                  {tip.why && <p className="text-ghost text-xs mt-2">{tip.why}</p>}
                </Card>
              ))}
            </div>
          )}

          {/* Strategy */}
          {activeTab === 'strategy' && (
            <Card>
              <p className="font-mono text-xs text-gold/70 mb-4 tracking-widest uppercase">Application Strategy</p>
              <p className="text-light text-sm leading-relaxed whitespace-pre-wrap">
                {output?.application_strategy || 'No strategy generated.'}
              </p>
            </Card>
          )}

          {/* Change Log */}
          {activeTab === 'changelog' && (
            <div className="space-y-3">
              <p className="text-xs text-ghost font-mono">The main changes to your CV, as described by the AI.</p>
              {changeLog.length === 0 ? (
                <Card><p className="text-ghost text-sm">No detailed change log available.</p></Card>
              ) : changeLog.map((c, i) => (
                <Card key={i}>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-2">
                    <div>
                      <p className="text-xs font-mono text-danger mb-1">ORIGINAL</p>
                      <p className="text-sm text-ghost line-through">{c.original}</p>
                    </div>
                    <div>
                      <p className="text-xs font-mono text-success mb-1">CHANGED TO</p>
                      <p className="text-sm text-success">{c.changed_to}</p>
                    </div>
                  </div>
                  <p className="text-xs text-muted border-t border-border pt-2 mt-2">{c.reason}</p>
                </Card>
              ))}
            </div>
          )}
        </div>

        {/* Data deleted notice */}
        <div className="mt-8 text-center">
          <p className="text-muted text-xs font-mono flex items-center justify-center gap-2">
            <svg className="w-3.5 h-3.5 text-success" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
            Your CV has been deleted from this server.
          </p>
        </div>
      </div>
    </div>
  )
}
