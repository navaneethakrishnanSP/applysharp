import { useEffect, useState } from 'react'
import Head from 'next/head'
import { analyze, getConfig } from '../lib/api'
import InputStage, { EMPTY_FORM } from '../components/InputStage'
import AnalyzingStage from '../components/Loading'
import PasswordStage from '../components/PasswordStage'
import QuestionsStage from '../components/QuestionsStage'
import ResultsStage from '../components/ResultsStage'

export default function App() {
  const [stage, setStage] = useState('loading')
  const [config, setConfig] = useState(null)
  const [password, setPassword] = useState('')
  const [form, setForm] = useState(EMPTY_FORM) // kept here so a failed analysis does not clear it
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [result, setResult] = useState(null)

  useEffect(() => {
    getConfig()
      .then(c => { setConfig(c); setStage(c.password_required ? 'password' : 'input') })
      .catch(e => { setError(e.message); setStage('offline') })
  }, [])

  useEffect(() => { window.scrollTo(0, 0) }, [stage])

  const handleAnalyze = async (data) => {
    setError('')
    setStage('analyzing')
    try {
      setAnalysis(await analyze(password, data))
      setStage('questions')
    } catch (e) {
      setError(e.message)
      setStage('input')
    }
  }

  return (
    <>
      <Head>
        <title>ApplySharp: tailor your CV without inventing anything</title>
        <meta name="description" content="Tailors your CV and cover letter to a job, and checks the result against your original." />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📄</text></svg>" />
      </Head>

      {stage === 'offline' && <p role="alert" className="p-10 text-center text-danger">{error}</p>}
      {stage === 'password' && (
        <PasswordStage onSuccess={(p) => { setPassword(p); setStage('input') }} />
      )}
      {stage === 'input' && (
        <InputStage form={form} setForm={setForm} config={config} serverError={error} onAnalyze={handleAnalyze} />
      )}
      {stage === 'analyzing' && <AnalyzingStage research={config.research_enabled} />}
      {stage === 'questions' && (
        <QuestionsStage analysisData={analysis} password={password}
          onBack={() => setStage('input')}
          onGenerate={(data) => { setResult(data); setStage('results') }} />
      )}
      {stage === 'results' && (
        <ResultsStage data={result} password={password}
          onRestart={() => { setForm(f => ({ ...EMPTY_FORM, cvFile: f.cvFile, linkedinFile: f.linkedinFile })); setStage('input') }} />
      )}
    </>
  )
}
