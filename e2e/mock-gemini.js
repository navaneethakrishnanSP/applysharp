// Stand-in for the Gemini REST API. It fails every call between POST /__fail and POST /__recover.
const http = require('node:http')

let failing = false
const prompts = []
const analysis = {
  keywords: ['Python', 'Kubernetes'], gaps_found: ['No Kubernetes experience shown'], auto_fixes: ['"recieve" is misspelled'],
  questions: [{ id: 'x', question: 'Have you used Kubernetes?', context: 'The job lists it.' }],
}
const cv = 'Ana Silva\n\nExperience\nBackend Engineer, Acme, Jan 2022 to Mar 2024\n- Cut hosting costs 12% with Python\n- Ran 7 Kubernetes clusters\n- Saved 450 hours a year'
const application = {
  cv_ats_version: cv, cv_human_version: cv, cover_letter: 'Dear Acme team, your work on payments is why I am applying for this role.',
  change_log: [{ original: 'Leveraged Python', changed_to: 'Cut hosting costs 12% with Python', reason: 'Leads with the result' }],
  application_strategy: 'Contact the hiring manager.',
}

http.createServer((req, res) => {
  let body = ''
  req.on('data', c => (body += c))
  req.on('end', () => {
    const send = (status, obj) => { res.writeHead(status, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)) }
    if (req.url === '/__fail' || req.url === '/__recover') { failing = req.url === '/__fail'; return send(200, {}) }
    if (req.url === '/__prompts') return send(200, prompts)
    if (!req.url.endsWith(':generateContent')) return send(200, {})
    if (failing) return send(503, {})
    const prompt = JSON.parse(body).contents[0].parts[0].text
    prompts.push(prompt)
    const answer = prompt.includes('"cv_ats_version"') ? application : analysis
    send(200, { candidates: [{ content: { parts: [{ text: JSON.stringify(answer) }] }, finishReason: 'STOP' }] })
  })
}).listen(4811)
