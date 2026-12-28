import { useState } from 'react'
import { Card, FileZone, GoldButton } from './ui'

export const EMPTY_FORM = {
  company: '', role: '', location: '', jobDescription: '', cvFile: null, linkedinFile: null,
}

const CV_TIPS = [
  'Use a text-based PDF or DOCX. Scanned images cannot be read.',
  'Single-column layouts read best. Text in columns can come out in the wrong order.',
  'Include every job and project. The result is built only from what is in your CV and your answers.',
]

export default function InputStage({ form, setForm, config, serverError, onAnalyze }) {
  const [localError, setLocalError] = useState('')
  const error = localError || serverError

  const set = (field) => (value) => setForm(f => ({ ...f, [field]: value }))
  const update = (field) => (e) => set(field)(e.target.value)

  const handleSubmit = (e) => {
    e.preventDefault()
    setLocalError('')
    if (![form.company, form.role, form.location].every(v => v.trim())) {
      setLocalError('Fill in the company, role and location.'); return
    }
    if (form.jobDescription.trim().length < 100) {
      setLocalError('Paste the full job description (at least 100 characters).'); return
    }
    if (!form.cvFile) { setLocalError('Add your CV.'); return }
    const tooBig = [form.cvFile, form.linkedinFile].find(f => f && f.size > config.max_file_mb * 1024 * 1024)
    if (tooBig) { setLocalError(`${tooBig.name} is larger than ${config.max_file_mb} MB.`); return }

    const fd = new FormData()
    fd.append('company', form.company)
    fd.append('role', form.role)
    fd.append('location', form.location)
    fd.append('job_description', form.jobDescription)
    fd.append('cv_file', form.cvFile)
    if (form.linkedinFile) fd.append('linkedin_file', form.linkedinFile)

    onAnalyze(fd)
  }

  return (
    <div className="min-h-screen pb-20">
      {/* Header */}
      <header className="border-b border-border px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded-lg bg-gold/10 border border-gold/20 flex items-center justify-center">
            <svg className="w-4 h-4 text-gold" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          </div>
          <span className="font-display text-lg text-bright">ApplySharp</span>
        </div>
      </header>

      <div className="max-w-3xl mx-auto px-4 pt-12">
        <div className="mb-10 animate-fade-up">
          <p className="font-mono text-xs text-gold/70 mb-2 tracking-widest uppercase">Step 01</p>
          <h2 className="font-display text-3xl text-bright mb-2">Tell us about the role</h2>
          <p className="text-ghost text-sm">ApplySharp compares your CV with the job, asks about the gaps, then writes a tailored CV and cover letter.</p>
        </div>

        <Card className="mb-8 animate-fade-up stagger-1">
          <p className="text-bright text-sm font-semibold mb-2">For the best result</p>
          <ul className="space-y-1.5 text-xs text-ghost">
            {CV_TIPS.map(t => <li key={t}>• {t}</li>)}
          </ul>
        </Card>

        <form onSubmit={handleSubmit} className="space-y-6 animate-fade-up stagger-2">
          {/* Job Details */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {[
              { field: 'company', label: 'Company Name', placeholder: 'e.g. Google' },
              { field: 'role', label: 'Job Role', placeholder: 'e.g. Backend Engineer' },
              { field: 'location', label: 'Location', placeholder: 'e.g. Singapore / Remote' },
            ].map(({ field, label, placeholder }) => (
              <div key={field}>
                <label htmlFor={field} className="block text-sm text-ghost mb-1.5">{label} <span className="text-gold">*</span></label>
                <input
                  id={field}
                  type="text"
                  value={form[field]}
                  onChange={update(field)}
                  placeholder={placeholder}
                  maxLength={200}
                  className="w-full bg-ink border border-border rounded-lg px-4 py-3 text-bright text-sm focus:outline-none focus:border-gold/50 placeholder:text-muted"
                />
              </div>
            ))}
          </div>

          {/* Job Description */}
          <div>
            <label htmlFor="jd" className="block text-sm text-ghost mb-1.5">
              Job Description <span className="text-gold">*</span>
              <span className="text-muted ml-2 text-xs">— Paste the full JD here (the more complete, the better)</span>
            </label>
            <textarea
              id="jd"
              value={form.jobDescription}
              onChange={update('jobDescription')}
              placeholder="Paste the complete job description here — include responsibilities, requirements, preferred skills, everything..."
              maxLength={config.max_job_description}
              rows={8}
              className="w-full bg-ink border border-border rounded-lg px-4 py-3 text-bright text-sm focus:outline-none focus:border-gold/50 placeholder:text-muted font-sans"
            />
            <p className="text-right text-xs text-muted mt-1 font-mono">{form.jobDescription.length}/{config.max_job_description}</p>
          </div>

          {/* File Uploads */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <FileZone
              label="Your CV"
              maxMb={config.max_file_mb}
              file={form.cvFile}
              onFile={set('cvFile')}
              required
            />
            <FileZone
              label="LinkedIn Profile PDF"
              sublabel="optional"
              maxMb={config.max_file_mb}
              file={form.linkedinFile}
              onFile={set('linkedinFile')}
            />
          </div>

          {/* LinkedIn PDF Instructions */}
          <div className="bg-info/5 border border-info/10 rounded-lg p-4">
            <p className="text-info text-xs font-semibold mb-1.5">How to download your LinkedIn PDF</p>
            <ol className="text-ghost text-xs space-y-1 list-none">
              <li><span className="text-info font-mono">01.</span> Go to your LinkedIn profile</li>
              <li><span className="text-info font-mono">02.</span> Click the "More" button → "Save to PDF"</li>
              <li><span className="text-info font-mono">03.</span> Upload that PDF here</li>
            </ol>
          </div>

          {/* Privacy notice */}
          <div className="flex items-start gap-2 text-xs text-muted">
            <svg className="w-4 h-4 text-muted mt-0.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
            </svg>
            <span>Your CV is sent to Google's Gemini API to be analysed. This server keeps it in memory only, and deletes it once your documents are written or the session expires.</span>
          </div>

          {error && (
            <div role="alert" className="bg-danger/10 border border-danger/20 rounded-lg px-4 py-3 text-danger text-sm">
              {error}
            </div>
          )}

          <GoldButton type="submit" className="w-full py-4 text-base">
            Analyse my application
          </GoldButton>
        </form>
      </div>
    </div>
  )
}
