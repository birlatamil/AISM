# AISM — AI SMS Platform

A production-ready SMS-to-AI platform that lets users send text messages to a Twilio phone number and receive intelligent replies generated entirely by a **locally hosted Mistral 7B** model running on your PC via [Ollama](https://ollama.com).

**Zero cloud AI costs.** All inference runs on your hardware.

---

## Architecture

```
User SMS
  → Twilio Webhook (POST)
    → ngrok / Cloudflare Tunnel
      → FastAPI Backend (your PC)
        → Ollama API (localhost:11434)
          → Mistral 7B generates reply
        → Twilio sends SMS response back
```

## Project Structure

```
AISM/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app factory & entrypoint
│   ├── config.py             # Centralised settings from .env
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── sms.py            # Twilio SMS webhook endpoint
│   │   └── health.py         # Health check & stats endpoints
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ollama_service.py # Local LLM integration
│   │   ├── twilio_service.py # SMS sending & message splitting
│   │   └── rate_limiter.py   # Per-user rate limiting
│   ├── database/
│   │   ├── __init__.py
│   │   ├── db.py             # SQLite connection & schema
│   │   └── models.py         # CRUD operations
│   └── models/
│       ├── __init__.py
│       └── schemas.py        # Pydantic request/response models
├── requirements.txt
├── run.py                    # Convenience runner
├── .env.example              # Environment variable template
├── .gitignore
└── README.md
```

---

## Prerequisites

| Tool    | Version | Purpose                |
| ------- | ------- | ---------------------- |
| Python  | 3.11+   | Runtime                |
| Ollama  | latest  | Local LLM server       |
| ngrok   | latest  | Public tunnel for dev  |
| Twilio  | account | SMS API                |

---

## Step-by-Step Setup

### 1. Install Ollama

Download and install Ollama from [ollama.com](https://ollama.com/download).

```bash
# Windows: download the installer from the website
# After installation, open a terminal and verify:
ollama --version
```

### 2. Pull the Mistral Model

```bash
ollama pull mistral
```

This downloads the Mistral 7B model (~4.1 GB). It will take a few minutes depending on your internet speed.

### 3. Start Ollama

```bash
ollama serve
```

Ollama runs on `http://localhost:11434` by default. Verify it's working:

```bash
curl http://localhost:11434/api/tags
```

You should see `mistral` listed in the models.

### 4. Set Up the Python Project

```bash
cd d:\HOBBY_PROJECTS\AISM

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 5. Configure Environment Variables

```bash
# Copy the template
copy .env.example .env
```

Edit `.env` and fill in your Twilio credentials:

```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_PHONE_NUMBER=+1XXXXXXXXXX
```

**Where to find these:**

1. Go to [Twilio Console](https://console.twilio.com/)
2. Your **Account SID** and **Auth Token** are on the main dashboard
3. Your **Phone Number** is under Phone Numbers → Manage → Active Numbers

### 6. Start the FastAPI Server

```bash
python run.py
```

The server starts at `http://localhost:8000`. Check the docs at `http://localhost:8000/docs`.

### 7. Set Up ngrok Tunnel

ngrok exposes your local server to the internet so Twilio can reach it.

```bash
# Install ngrok: https://ngrok.com/download
# Then run:
ngrok http 8000
```

ngrok will show a public URL like:
```
Forwarding  https://abc123.ngrok-free.app → http://localhost:8000
```

Copy this URL.

### 8. Configure Twilio Webhook

1. Go to [Twilio Console](https://console.twilio.com/)
2. Navigate to **Phone Numbers** → **Manage** → **Active Numbers**
3. Click on your phone number
4. Under **Messaging Configuration**:
   - Set **"A message comes in"** to **Webhook**
   - Enter: `https://abc123.ngrok-free.app/sms/webhook`
   - Method: **HTTP POST**
5. Click **Save Configuration**

Now any SMS sent to your Twilio number will be forwarded to your local server!

---

## How It Works

### Twilio → Your Server

When someone texts your Twilio number, Twilio sends an HTTP POST to your webhook URL with form data:

| Field        | Example              | Description            |
| ------------ | -------------------- | ---------------------- |
| `From`       | `+14155551234`       | Sender's phone number  |
| `To`         | `+18005551234`       | Your Twilio number     |
| `Body`       | `What is gravity?`   | The SMS message text   |
| `MessageSid` | `SMxxxx...`          | Unique message ID      |

### Your Server → Ollama

The backend sends the user's message to Ollama's local API:

```
POST http://localhost:11434/api/generate
{
    "model": "mistral",
    "prompt": "[INST] <system prompt> User: What is gravity? [/INST]",
    "stream": false,
    "options": {"temperature": 0.7, "num_predict": 200}
}
```

The system prompt is engineered to produce short, SMS-friendly replies (under 160 characters when possible).

### Your Server → Twilio

The server returns a **TwiML** XML response that tells Twilio what to send back:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>Gravity is the force of attraction between objects with mass. Earth's gravity pulls you toward its center at 9.8 m/s².</Message>
</Response>
```

---

## API Endpoints

| Method | Path            | Description                        |
| ------ | --------------- | ---------------------------------- |
| GET    | `/`             | API info                           |
| GET    | `/health`       | System health (DB + Ollama status) |
| GET    | `/stats`        | Platform usage statistics          |
| GET    | `/docs`         | Interactive API documentation      |
| POST   | `/sms/webhook`  | Twilio SMS webhook (main endpoint) |
| POST   | `/sms/test`     | Dev endpoint to test outbound SMS  |

---

## Testing Without Twilio

You can test the Ollama integration directly using curl:

```bash
# Health check
curl http://localhost:8000/health

# Simulate an incoming SMS (won't actually send a reply via Twilio)
curl -X POST http://localhost:8000/sms/webhook \
  -d "From=+14155551234" \
  -d "To=+18005551234" \
  -d "Body=What is the capital of France?" \
  -d "MessageSid=test123"
```

---

## Configuration Reference

| Variable                    | Default                           | Description                         |
| --------------------------- | --------------------------------- | ----------------------------------- |
| `TWILIO_ACCOUNT_SID`       | —                                 | Twilio Account SID                  |
| `TWILIO_AUTH_TOKEN`         | —                                 | Twilio Auth Token                   |
| `TWILIO_PHONE_NUMBER`      | —                                 | Your Twilio phone number (E.164)    |
| `OLLAMA_BASE_URL`          | `http://localhost:11434`          | Ollama API base URL                 |
| `OLLAMA_MODEL`             | `mistral`                         | Model name to use                   |
| `OLLAMA_TIMEOUT`           | `60`                              | Timeout in seconds for LLM requests |
| `HOST`                     | `0.0.0.0`                         | Server bind host                    |
| `PORT`                     | `8000`                            | Server port                         |
| `DEBUG`                    | `false`                           | Enable auto-reload                  |
| `DATABASE_URL`             | `sqlite+aiosqlite:///./aism.db`   | SQLite database path                |
| `RATE_LIMIT_MAX_REQUESTS`  | `10`                              | Max SMS per user per window         |
| `RATE_LIMIT_WINDOW_SECONDS`| `60`                              | Rate limit window (seconds)         |
| `SMS_MAX_LENGTH`           | `160`                             | Max characters per SMS segment      |
| `SMS_MAX_SEGMENTS`         | `3`                               | Max SMS segments for long replies   |
| `LOG_LEVEL`                | `INFO`                            | Logging level                       |

---

## Database Schema

**users**

| Column        | Type    | Description                 |
| ------------- | ------- | --------------------------- |
| id            | INTEGER | Primary key                 |
| phone_number  | TEXT    | Unique, E.164 format        |
| display_name  | TEXT    | Optional friendly name      |
| is_blocked    | INTEGER | 0 = active, 1 = blocked     |
| created_at    | TEXT    | ISO timestamp                |
| updated_at    | TEXT    | ISO timestamp                |

**messages**

| Column      | Type    | Description                       |
| ----------- | ------- | --------------------------------- |
| id          | INTEGER | Primary key                       |
| user_id     | INTEGER | FK → users.id                     |
| direction   | TEXT    | 'inbound' or 'outbound'           |
| body        | TEXT    | Message content                   |
| twilio_sid  | TEXT    | Twilio message SID (if available) |
| token_count | INTEGER | Token usage (for tracking)        |
| created_at  | TEXT    | ISO timestamp                     |

---

## Debugging

### Ollama not responding

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# If not, start it:
ollama serve

# Verify the model is downloaded:
ollama list

# Test generation directly:
curl -X POST http://localhost:11434/api/generate -d '{
  "model": "mistral",
  "prompt": "Say hello in one sentence",
  "stream": false
}'
```

### Twilio not reaching your server

```bash
# Check ngrok is running and showing requests
ngrok http 8000

# Look at the ngrok web inspector at http://localhost:4040
# It shows all incoming requests and responses

# Verify your server is accessible:
curl https://your-ngrok-url.ngrok-free.app/health
```

### Common Issues

| Problem                          | Solution                                          |
| -------------------------------- | ------------------------------------------------- |
| `Cannot reach Ollama`            | Run `ollama serve` in a separate terminal          |
| `Model not found`               | Run `ollama pull mistral`                          |
| Twilio returns error             | Check webhook URL in Twilio console matches ngrok  |
| SMS not received                 | Check Twilio logs in the console for delivery info |
| Slow responses                   | Normal — Mistral 7B takes 5-15s on CPU             |
| Rate limit hit                   | Wait 60 seconds or adjust `.env` settings          |

---

## Using Cloudflare Tunnel (Alternative to ngrok)

For a more permanent tunnel:

```bash
# Install cloudflared
# https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/

cloudflared tunnel --url http://localhost:8000
```

This gives you a `*.trycloudflare.com` URL that you can use as your Twilio webhook.

---

## Performance Notes

- **GPU**: If you have an NVIDIA GPU with 8+ GB VRAM, Ollama will use it automatically for much faster inference (1-3 seconds)
- **CPU**: On CPU-only, expect 5-15 seconds per response depending on your hardware
- **RAM**: Mistral 7B needs ~4-6 GB of RAM when loaded
- **Concurrent Users**: The system handles multiple users via async processing, but LLM inference is sequential through Ollama

---

## License

Private project. All rights reserved.
