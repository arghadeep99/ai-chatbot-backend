# AI Chatbot API

## About

This project is a FastAPI backend for an AI chatbot application. It supports user registration, login, email verification, password reset, and authenticated chat interactions powered by OpenAI. User data and chat history are stored in PostgreSQL, and the chat API also supports streamed responses for a smoother frontend experience.

FastAPI backend for an authenticated AI chat app with:

- Email/password registration and login
- Email verification and password reset flows
- OpenAI-powered chat responses
- Optional streaming chat over Server-Sent Events
- PostgreSQL persistence for users and chat history

## What You Need

- Python 3.8+
- PostgreSQL
- An OpenAI API key
- Optional SMTP credentials for sending verification and reset emails

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## PostgreSQL

Set your DB connection before running:

```bash
export DATABASE_URL="postgresql://postgres:YOUR_PASSWORD@localhost:5432/aichatbot"
```

If the database does not exist yet, create it:

```bash
createdb aichatbot
```

If you are using a different PostgreSQL user, host, or port, update the connection string accordingly.

## Environment for Auth

Copy `.env.example` to `.env` (or just export the variables) and set `JWT_SECRET`:

```bash
export JWT_SECRET="YOUR_LONG_RANDOM_SECRET"
```

This secret is used to sign access tokens, email verification tokens, and password reset tokens.

## OpenAI chat setup

Set your OpenAI API key and optionally choose a model:

```bash
export OPENAI_API_KEY="your_openai_api_key"
export OPENAI_MODEL="gpt-4.1-mini"
```

This project is pinned to an `openai` SDK version that supports Python 3.8.

If you change `OPENAI_MODEL`, make sure the model exists in your OpenAI account and supports the Responses API.

## Email setup

To send verification emails after registration, set SMTP variables:

```bash
export SMTP_HOST="smtp.example.com"
export SMTP_PORT="587"
export SMTP_USERNAME="your_username"
export SMTP_PASSWORD="your_password"
export SMTP_USE_TLS="true"
export EMAIL_FROM="no-reply@example.com"
export APP_BASE_URL="http://127.0.0.1:8001"
export FRONTEND_URL="http://localhost:5173"
```

If SMTP is not configured, registration still works, but the app returns the verification link in the response for development purposes.

`FRONTEND_URL` should point to the page in your frontend app that handles email verification. That page should read the `token` query parameter and then call the backend verification API.

The backend URL in the email is URL-encoded before sending, so the frontend should use the token exactly as it appears in the query string and pass it to the backend without modifying it.

The same `FRONTEND_URL` is also used for password reset emails, which should route to a frontend page like `/reset-password?token=...`.

Useful defaults during development:

- `APP_BASE_URL` should point to the backend API, usually `http://127.0.0.1:8000`
- `FRONTEND_URL` should point to your frontend dev server, usually `http://localhost:5173`

## CORS

If your frontend is hosted on a different domain, whitelist it with `ALLOWED_ORIGINS`:

```bash
export ALLOWED_ORIGINS="https://frontend.example.com,https://www.frontend.example.com"
```

For local development, the backend already allows common React/Vite ports like `3000` and `5173` on `localhost` and `127.0.0.1`.

If you still see browser CORS errors, confirm that the frontend origin matches exactly, including protocol and port.

## API Overview

Auth routes:

- `POST /users/register` create a new account
- `POST /users/verify-email` verify an email token from the frontend
- `GET /users/verify-email?token=...` verify directly from a backend link
- `POST /users/login` return a bearer access token
- `POST /users/forgot-password` generate a reset token
- `POST /users/reset-password` set a new password
- `GET /users/me` fetch the current authenticated user

Chat routes:

- `POST /chat` send one message and receive a full assistant reply
- `POST /chat/stream` send one message and receive streamed SSE chunks

Auth header format for protected endpoints:

```bash
Authorization: Bearer YOUR_ACCESS_TOKEN
```

The chat endpoints store conversation history in PostgreSQL and automatically keep only the most recent turns.

## Run

```bash
uvicorn main:app --reload
```

If you run Uvicorn from the project root instead of `backend/`, use:

```bash
uvicorn backend.main:app --reload
```

Open:
- http://127.0.0.1:8000/
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/docs

## Troubleshooting

- If startup fails with a database error, confirm `DATABASE_URL` points to a reachable PostgreSQL instance.
- If login returns `Email not verified`, use the verification link from the register response or email.
- If chat returns `Failed to get response from OpenAI`, confirm `OPENAI_API_KEY` and `OPENAI_MODEL`.
- If email links look wrong, verify `APP_BASE_URL` and `FRONTEND_URL`.
