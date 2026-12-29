# ApplySharp

Tailor your CV to a job without letting the AI make things up.

Upload your CV and paste a job description. ApplySharp finds the gaps, asks you about them, then
writes a tailored CV and cover letter. A separate rule-based check then flags every number and
job skill in them that is not in your CV, LinkedIn or answers.

![ApplySharp results page](docs/results.png)

## What it does

- Reads PDF and DOCX CVs, and optionally your LinkedIn PDF to spot mismatches
- Asks targeted questions, so new facts come from you
- Writes an application-form CV, a CV for human readers and a cover letter, each downloadable as DOCX
- Shows job-keyword coverage before and after
- Flags unsupported numbers, skills and leftover clichés with plain code, not with the AI
- Researches the company and role through Tavily if you add a key

## Run it

You need a [Gemini API key](https://aistudio.google.com/apikey).

### Docker

```bash
docker build -t applysharp .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key -e APP_PASSWORD=choose_one applysharp
# open http://localhost:8000
```

### From source

You need Python 3.11+ and Node 20.9+.

```bash
cp backend/.env.example backend/.env        # then set GEMINI_API_KEY
pip install -r backend/requirements.txt
npm --prefix frontend ci

# terminal 1, API on http://localhost:8000
uvicorn app.main:build --factory --app-dir backend --env-file backend/.env --no-proxy-headers

# terminal 2, open http://localhost:3000
npm --prefix frontend run dev
```

### Deploying

- Set `APP_PASSWORD`. Without it, anyone who finds the URL can spend your API credit.
- Behind a reverse proxy, set `TRUSTED_PROXY_HOPS` to the number of proxies. Otherwise all visitors
  share one rate limit.
- Run a single worker. Sessions and rate limits are held in memory.
- To host the frontend separately, build it with `NEXT_PUBLIC_API_URL` set to the backend's URL and
  add the frontend's URL to `ALLOWED_ORIGINS`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | required | Stays on the server |
| `APP_PASSWORD` | none | Shared password for the whole app |
| `TAVILY_API_KEY` | none | Turns on company and role research |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Any Gemini model that supports `generateContent` |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.6-flash,gemini-3.5-flash-lite` | Tried in order when a model is slow, busy or retired; set empty for none |
| `GEMINI_BASE_URL` | Google's API | Point at a proxy or a mock |
| `GEMINI_TIMEOUT_SECONDS` | `75` | Time allowed per model |
| `GEMINI_HEDGE_SECONDS` | `25` | Start the next model as well after this long without an answer; the first answer wins. Both requests may be billed |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | Comma-separated frontend origins |
| `TRUSTED_PROXY_HOPS` | `0` | Reverse proxies in front of the app |
| `ANALYSES_PER_HOUR` / `ANALYSES_PER_DAY` | `3` / `8` | Per-IP limits |
| `MAX_FILE_MB` | `5` | Upload limit |
| `SESSION_TTL_MINUTES` | `60` | How long an unfinished session is kept |
| `STATIC_DIR` | none | Built frontend to serve (set in the Docker image) |

## Privacy

- CV text, LinkedIn text, the job description and your answers are sent to the Gemini API.
- With research on, only the company, role and location are sent to Tavily.
- The server writes nothing to disk. A session is deleted once your documents are written, or after
  `SESSION_TTL_MINUTES` if you stop halfway.

## Limitations

- The checks catch figures and skills named in the job description. They miss numbers written as
  words and invented responsibilities, so read the result before you send it.
- Keyword coverage is a text match. It is not a score from any real applicant tracking system.
- Scanned CVs are not supported.

## Tests

```bash
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest && cd ..

npm ci && npm --prefix frontend ci && npx playwright install chromium
npm run e2e        # full browser flow against a mock Gemini server
```

Set `PYTHON` to your virtual environment's interpreter if `python` is not on your path.

## License

[MIT](LICENSE)
