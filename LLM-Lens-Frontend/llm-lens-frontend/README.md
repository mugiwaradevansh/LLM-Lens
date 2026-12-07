# LLM Lens — Frontend

A calm, inspectable LLM experimentation workspace. Compare two generation configurations with exactly the same prompt, chat with a streaming model, and inspect the real FastAPI request and response metrics.

## Stack

- React 19 + TypeScript (strict mode)
- Vite 7, CSS design tokens, Lucide icons
- React Markdown (raw HTML disabled; remote images disabled)
- Vitest and Playwright

The frontend connects to the FastAPI backend in this repository.

## Run locally

Prerequisites: Node.js 20.19+ or 22.12+ (Node 24 recommended), npm, Python 3.11+, and the existing backend.

### Terminal 1 — backend

From the backend folder:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e .
```

Copy `.env.example` to `.env` (Windows: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`). Keep `DEMO_MODE=true` and `APP_API_KEY=demo-local-key`. No OpenAI key is needed for demo mode.

```bash
python -m uvicorn app.main:app --reload --port 8000
```

### Terminal 2 — frontend

From this frontend folder:

```bash
npm ci
npm run dev
```

Open **http://localhost:5173**. The frontend checks the backend, its models, and the application key. When **Demo API online** appears, run a comparison or open Playground. The default demo setup accepts a blank key field or `demo-local-key`. A customized setup requires the running backend’s `APP_API_KEY`. Restart the backend after editing its `.env`, then click **Check connection**.

The Vite development/preview proxy forwards /api/* to http://127.0.0.1:8000. If the backend is on another local port, copy the frontend .env.example to .env and change LENS_API_ORIGIN, then restart Vite.

## Project structure

```text
llm-lens-frontend/
├── public/lens.svg        # original lens mark
├── src/
│   ├── main.tsx           # application entry
│   ├── App.tsx            # navigation and connection state
│   ├── Compare.tsx        # shared prompt, A/B experiment
│   ├── Playground.tsx     # conversation and streaming
│   ├── Reference.tsx      # API reference
│   ├── components.tsx     # accessible shared UI
│   ├── api.ts             # HTTP client and SSE parsing
│   ├── types.ts           # API contracts
│   ├── utils.ts           # validation and metric formatting
│   └── styles.css         # Quiet Intelligence visual system
├── tests/                 # units: validation, HTTP, SSE
├── scripts/smoke.cjs      # real-browser integration smoke test
├── .env.example
├── index.html
├── package.json
├── package-lock.json
├── tsconfig.json
└── vite.config.ts
```

## API contracts

| Route | UI use |
| --- | --- |
| GET /health | Backend status and mode |
| GET /models | Populate model selectors |
| GET /auth/check | Verify the app key before enabling queries |
| POST /compare | Independent A/B results and partial errors |
| POST /chat | Non-streaming conversation |
| POST /chat/stream | Server-sent delta/done/error events |
| GET /docs | Swagger UI; /openapi.json is proxied in local development |

Requests use the app API key in the X-API-Key header. The connection settings screen accepts a custom app key temporarily in React memory, not in localStorage. The public demo key is supplied only after health confirms demo mode; never enter an OpenAI provider key in the frontend.

## Tests and builds

```bash
npm test
npm run build
npm run preview
```

For real-browser integration, start both development servers in demo mode using the default key, then:

```bash
npx playwright install chromium
npm run test:browser
```

Optional environment variables: LENS_TEST_URL (defaults to localhost:5173), LENS_SCREENSHOTS (existing output directory), CHROMIUM_EXECUTABLE (custom Chromium executable path). The smoke test covers compare, inspector, changed configuration, bad API key, streaming, standard chat, cancellation, new chat, reference and mobile layout.

## Deployment notes

Deploy the output of npm run build (dist/) to a static host, and run FastAPI separately. Prefer same-origin /api reverse proxy, including SSE pass-through and /openapi.json for Swagger. Alternatively, set VITE_API_BASE_URL to the HTTPS backend URL **before building**, and explicitly allow the frontend origin in the backend CORS_ORIGINS. Do not put secrets into VITE_* variables: they become browser-visible. Vite's dev and preview servers are not production servers.

For a publicly accessible portfolio demo, run the backend in demo mode. For live mode, protect the backend with a private app key and appropriate authentication, per-user limits, spending limits and monitoring before permitting public traffic. The browser does not embed any private provider/app key.

## Intentional limitations

- Demo responses are simulated; output and speed metrics are legitimately unavailable because no provider tokens are measured. A dash means unavailable, not zero.
- One comparison run does not establish benchmark performance.
- Conversations and app key are held in memory; refreshing resets them.
- Stop cancels browser requests; a provider may already have processed some tokens.
- Live provider testing requires your actual backend provider credentials. The included offline and browser tests use demo mode.
