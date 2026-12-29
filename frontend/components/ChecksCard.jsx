import { Card, Tag } from './ui'

// Results of the server's rule-based checks. The AI does not take part in these.
export default function ChecksCard({ checks }) {
  const { unsupported_numbers: numbers, coverage_before: before, coverage_after: after } = checks
  const total = after.matched.length + after.missing.length

  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8 animate-fade-up">
      <Card className={numbers.length ? 'border-danger/60' : ''}>
        <p className="font-mono text-xs text-ghost mb-2">NUMBERS CHECK</p>
        {numbers.length ? (
          <>
            <p className="text-danger text-sm mb-2">Not in your CV or answers. Verify or remove these:</p>
            <div className="flex flex-wrap gap-1.5">{numbers.map(n => <Tag key={n} color="danger">{n}</Tag>)}</div>
          </>
        ) : <p className="text-success text-sm">Every number appears in your CV, LinkedIn or answers.</p>}
      </Card>
      <Card>
        <p className="font-mono text-xs text-ghost mb-2">JOB KEYWORDS</p>
        {total ? (
          <>
            <p className="font-display text-2xl text-bright">{before.matched.length} → {after.matched.length} of {total}</p>
            {after.missing.length > 0 && (
              <p className="text-ghost text-xs mt-1">Still missing: {after.missing.join(', ')}</p>
            )}
          </>
        ) : <p className="text-ghost text-sm">No keywords were found in the job description.</p>}
      </Card>
      <Card>
        <p className="font-mono text-xs text-ghost mb-2">CLICHÉS</p>
        <p className="font-display text-2xl text-bright">{checks.ai_words_removed.length} removed</p>
        {checks.ai_words_remaining.length > 0 && (
          <p className="text-danger text-xs mt-1">Still present: {checks.ai_words_remaining.join(', ')}</p>
        )}
      </Card>
    </div>
  )
}
