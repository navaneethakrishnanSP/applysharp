import { useCallback, useRef, useState } from 'react'

export function Tag({ children, color = 'gold' }) {
  const colors = {
    gold: 'bg-gold/10 text-gold border-gold/20',
    danger: 'bg-danger/10 text-danger border-danger/20',
    success: 'bg-success/10 text-success border-success/20',
    info: 'bg-info/10 text-info border-info/20',
    muted: 'bg-muted/10 text-ghost border-muted/20',
  }
  return (
    <span className={`inline-block text-xs font-mono px-2 py-0.5 rounded border ${colors[color]}`}>
      {children}
    </span>
  )
}

export function Card({ children, className = '' }) {
  return (
    <div className={`bg-panel border border-border rounded-xl p-5 ${className}`}>
      {children}
    </div>
  )
}

export function Spinner({ size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" className="animate-spin">
      <circle cx="12" cy="12" r="10" stroke="#1e2938" strokeWidth="3" fill="none" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke="#e8b44a" strokeWidth="3" fill="none" strokeLinecap="round" />
    </svg>
  )
}

export function GoldButton({ children, onClick, disabled, loading, type = 'button', className = '' }) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled || loading}
      className={`relative flex items-center justify-center gap-2 px-6 py-3 bg-gold text-ink font-semibold font-sans text-sm rounded-lg transition-all hover:bg-gold/90 active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed ${className}`}
    >
      {loading && <Spinner size={16} />}
      {children}
    </button>
  )
}

export function GhostButton({ children, onClick, className = '' }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-4 py-2.5 text-sm text-ghost border border-border rounded-lg hover:border-gold/40 hover:text-light transition-all ${className}`}
    >
      {children}
    </button>
  )
}

export function FileZone({ label, sublabel, file, onFile, maxMb, accept = '.pdf,.docx', required }) {
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef()

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files[0]
    if (f) onFile(f)
  }, [onFile])

  const handleChange = (e) => {
    const f = e.target.files[0]
    if (f) onFile(f)
  }

  return (
    <div>
      <label className="block text-sm text-ghost mb-2 font-sans">
        {label} {required && <span className="text-gold">*</span>}
        {sublabel && <span className="text-muted ml-1 text-xs">— {sublabel}</span>}
      </label>
      <div
        className={`drop-zone border-2 border-dashed border-border rounded-xl p-6 text-center cursor-pointer ${dragging ? 'active' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        role="button" tabIndex={0}
        onClick={() => inputRef.current.click()}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); inputRef.current.click() } }}
      >
        <input ref={inputRef} type="file" aria-label={label} accept={accept} onChange={handleChange} onClick={(e) => e.stopPropagation()} />
        {file ? (
          <div className="flex items-center justify-center gap-3">
            <svg className="w-5 h-5 text-success" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span className="text-success font-mono text-sm">{file.name}</span>
            <span className="text-muted text-xs">({(file.size / 1024).toFixed(0)} KB)</span>
          </div>
        ) : (
          <div>
            <svg className="w-8 h-8 text-muted mx-auto mb-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
            </svg>
            <p className="text-ghost text-sm">Drop a file here or <span className="text-gold">click to browse</span></p>
            <p className="text-muted text-xs mt-1">PDF or DOCX, up to {maxMb} MB</p>
          </div>
        )}
      </div>
    </div>
  )
}
