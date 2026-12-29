# SmartServe AI — Task 4: Multi-Channel Deployment & Human Handoff

Built on the submitted SmartServe Task 3 project. The existing Gemini agent, SQLite business tools, multilingual E5 semantic search, ChromaDB RAG and five knowledge documents are retained. Task 4 adds a channel-independent API, web widget, Telegram Webhook, conversation persistence and support dashboard.

## Architecture

```mermaid
flowchart LR
    W[Web Chat Widget] --> B[FastAPI Backend]
    T[Telegram Webhook] --> B
    D[Staff Dashboard] --> B
    B --> A[Agent Core]
    B --> M[(SQLite Conversations and Messages)]
    A --> M
    A --> G[Gemini]
    A --> R[Task 3 RAG / ChromaDB]
    A --> O[Task 2 Business Tools / SQLite]
    B --> T
    B --> W
```

### Run on Windows (PowerShell)

Extract the ZIP. Open **the extracted SmartServe_Task4 folder** in VS Code, then open its terminal. Use Python 3.11 or the version used successfully on Task 3.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open the local `.env` in VS Code. Replace the placeholders for:
- GEMINI_API_KEY: your existing working Task 3 key.
- GEMINI_MODEL: use the exact model that worked for your Task 3 key. The example retains the model name from your original project; availability depends on your account.
- TELEGRAM_BOT_TOKEN: the BotFather token.
- TELEGRAM_WEBHOOK_SECRET: a new random secret consisting of letters, digits, underscores or hyphens (e.g. generate with Python `python -c "import secrets; print(secrets.token_hex(32))"`).
- ADMIN_USERNAME and ADMIN_PASSWORD: choose your own strong staff credentials.

Do not share this file, commit it, or include it in the submission. The supplied knowledge and customer records are fictional demo data.

Build the vector database (first run needs network access to download E5):
```powershell
.\.venv\Scripts\python.exe ingest.py
```

Start one shared backend:
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend:app --host 0.0.0.0 --port 8010
```

Open:
- Customer site: http://127.0.0.1:8010/
- Staff dashboard: http://127.0.0.1:8010/dashboard (use the credentials in the local .env)
- API documentation: http://127.0.0.1:8010/docs
- Health: http://127.0.0.1:8010/health

The database is initialized automatically. The old `app.py` and `admin.py` were retained for reference; **do not run them for Task 4**. Use the single FastAPI backend.

### Public link and Telegram

Create a Telegram bot using @BotFather if you do not already have one. Configure its token in .env and restart the server. Open a second terminal and use a locally installed Cloudflare Tunnel or ngrok client:
```powershell
cloudflared tunnel --url http://127.0.0.1:8010
```

Keep both terminals running. Copy the public HTTPS URL printed by the tunnel. Open a third terminal:
```powershell
.\.venv\Scripts\python.exe set_webhook.py https://YOUR-PUBLIC-TUNNEL-URL
```
Use your actual URL, not the example. Re-register the webhook whenever the temporary tunnel URL changes. Check Telegram with /start and /human. Telegram uses Webhook, not polling.

The widget can be embedded on a different site using:
```html
<script src="https://YOUR-PUBLIC-TUNNEL-URL/widget.js"></script>
```

## API endpoints

| Method | Path | Access |
|---|---|---|
| POST | /api/chat | Web session |
| GET | /api/session/{session} | Random browser session ID |
| GET | /api/conversations | Staff |
| GET | /api/conversations/{id} | Staff |
| POST | /api/conversations/{id}/reply | Staff |
| POST | /api/conversations/{id}/release | Staff |
| POST | /webhooks/telegram | Telegram secret |
| GET | /health | Public |

The web adapter sends a random persistent browser ID as conversation_id. The Telegram adapter maps private chat_id to a unique conversation. Messages and channel state are stored in SQLite. The agent reads the last 12 messages and an extractive rolling summary of older messages; the dashboard shows the full history. The same conversation service handles both channels.

### Verification

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_task4.py
```

These are local integration tests with mocked Gemini and Telegram, **not evidence of live external service success**. Manual live verification is required after setting your real keys and URL.

1. Web: ask "شو سياسة الإلغاء عندكم؟" and verify actual source label.
2. Refresh the page, then ask "شو كان آخر سؤال سألتك ياه؟".
3. Telegram: /start, ask "قديش سعر تصميم الموقع؟", check available services and price.
4. Telegram: ask for consultation on Sunday, supply the demo customer details if requested, select a time and confirm using the inline button.
5. Web: "بدي أحكي مع موظف"; verify waiting_human.
6. Send "مرحبا؟" — the agent should remain silent.
7. Staff dashboard: select the waiting conversation, read the summary, send a reply and see it appear in the original Web chat.
8. Click Release and send a new customer question.
9. Telegram: submit "صرلي يومين بستنى حدا يرد علي!!" and verify high priority.
10. Ask about designing games and verify it offers transfer without automatically doing so.
11. Send more than 20 messages within 60 seconds to one session; verify friendly rate-limit response.
12. Use two clients concurrently and verify isolated histories.
13. Stop/restart the backend and verify persistence.

## Submission checklist

- GitHub repository containing source, README, diagram and .env.example only (no actual .env, database files, virtual environment, vector database or credentials).
- 4–6-minute video showing at least four test scenarios, including the entire handoff (5–8).
- Public HTTPS URL for the demonstration.

### Demo scope and operational notes

SQLite and one Uvicorn worker are used for this student challenge. Basic authentication requires HTTPS outside localhost. The original Task 3 identity-by-demo-email/phone is not sufficient for real customers; use verified accounts before deployment with real personal information. The agent uses the original Gemini SDK and RAG; external credentials/model access, vector ingestion and real Telegram delivery must be tested manually. The conversation summary is extractive rather than a separate LLM-generated summary. No WhatsApp bonus is included. A temporary tunnel is only available while the process is running. Staff delivery retries are exposed; for production add a durable outbox, stronger authorization, moderation and monitoring.
