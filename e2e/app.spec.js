const { test, expect } = require('@playwright/test')
const fs = require('node:fs')

const MOCK = 'http://127.0.0.1:4811'
const JD = 'We are hiring a backend engineer with strong Python and Kubernetes experience to run our payments platform.'

function pdf(text) {
  const stream = `BT /F1 12 Tf 72 720 Td (${text}) Tj ET`
  const objs = ['<</Type/Catalog/Pages 2 0 R>>', '<</Type/Pages/Kids[3 0 R]/Count 1>>',
    '<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>',
    `<</Length ${stream.length}>>stream\n${stream}\nendstream`, '<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>']
  let out = '%PDF-1.4\n'
  const offsets = objs.map((o, i) => { const at = out.length; out += `${i + 1} 0 obj${o} endobj\n`; return at })
  const xref = out.length
  out += `xref\n0 6\n0000000000 65535 f \n${offsets.map(o => `${String(o).padStart(10, '0')} 00000 n \n`).join('')}`
  return Buffer.from(`${out}trailer<</Size 6/Root 1 0 R>>\nstartxref\n${xref}\n%%EOF`)
}

async function login(page) {
  await page.goto('/')
  await page.getByLabel('Access password').fill('pässword')
  await page.getByRole('button', { name: 'Continue' }).click()
}

async function fillForm(page) {
  await page.getByLabel('Company Name').fill('Acme')
  await page.getByLabel('Job Role').fill('Backend Engineer')
  await page.getByLabel('Location').fill('Remote')
  await page.getByLabel(/^Job Description/).fill(JD)
  await page.getByLabel('Your CV').setInputFiles({
    name: 'cv.pdf', mimeType: 'application/pdf',
    buffer: pdf('Ana Silva. Leveraged Python to cut hosting costs 12% at Acme, 2022 to 2024'),
  })
}

test('wrong password is rejected before the form is shown', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Access password').fill('nope')
  await page.getByRole('button', { name: 'Continue' }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'Wrong password' })).toBeVisible()
  await expect(page.getByLabel('Company Name')).toHaveCount(0)
})

test('tailors a CV, flags an invented number and downloads a DOCX', async ({ page, request }) => {
  await login(page)
  await fillForm(page)
  await page.getByRole('button', { name: 'Analyse my application' }).click()

  await expect(page.getByText('JOB KEYWORDS IN YOUR CV (1/2)')).toBeVisible()
  await page.getByLabel('Have you used Kubernetes?').fill('Yes, I ran 7 clusters')

  await request.post(`${MOCK}/__fail`)
  await page.getByRole('button', { name: 'Write my CV and cover letter' }).click()
  await expect(page.getByText(/AI service is overloaded/)).toBeVisible()
  await request.post(`${MOCK}/__recover`)
  await page.getByRole('button', { name: 'Write my CV and cover letter' }).click()

  await expect(page.getByText(/Not in your CV or answers/)).toBeVisible()
  await expect(page.getByText('450', { exact: true })).toBeVisible()
  await expect(page.getByText('Kubernetes', { exact: true })).toHaveCount(0) // confirmed by the answer
  await expect(page.getByText('1 → 2 of 2')).toBeVisible()
  const prompts = await (await request.get(`${MOCK}/__prompts`)).json()
  expect(prompts.at(-1)).toContain('Question: Have you used Kubernetes?\nAnswer: Yes, I ran 7 clusters')

  if (process.env.SCREENSHOT) await page.screenshot({ path: process.env.SCREENSHOT, animations: 'disabled' })

  const [download] = await Promise.all([
    page.waitForEvent('download'), page.getByRole('button', { name: 'Download DOCX' }).click()])
  expect(download.suggestedFilename()).toBe('cv-ats.docx')
  expect(fs.readFileSync(await download.path()).subarray(0, 2).toString()).toBe('PK')
})

test('a failed analysis keeps everything the user typed', async ({ page, request }) => {
  await login(page)
  await fillForm(page)
  await request.post(`${MOCK}/__fail`)
  await page.getByRole('button', { name: 'Analyse my application' }).click()
  await expect(page.getByText(/AI service is overloaded/)).toBeVisible()
  await request.post(`${MOCK}/__recover`)
  await expect(page.getByLabel('Company Name')).toHaveValue('Acme')
  await expect(page.getByLabel(/^Job Description/)).toHaveValue(JD)
  await expect(page.getByText('cv.pdf')).toBeVisible()
})
