# Project Structure And Workflow

This document explains how the backend is organized and how data flows through the system.

## High-Level Purpose

This backend provides:

- User registration and authentication
- Email verification and password reset flows
- A chat API powered by OpenAI
- PostgreSQL persistence for users, sessions, and messages
- Optional streamed responses using Server-Sent Events
in Laravel
The application is built with FastAPI and uses SQLAlchemy for database access.

## Directory Layout

```text
backend/
├── main.py
├── README.md
├── PROJECT_STRUCTURE_AND_WORKFLOW.md
├── requirements.txt
└── app/
    ├── __init__.py
    ├── config.py
    ├── db.py
    ├── email_utils.py
    ├── models.py
    ├── openai_client.py
    ├── routes_chat.py
    ├── routes_users.py
    └── security.py
```

## File Responsibilities

### `main.py`

This is the application entrypoint.

Responsibilities:

- Creates the FastAPI app instance
- Configures CORS
- Registers the user and chat routers
- Runs database initialization during app startup
- Exposes basic health routes

Important routes defined here:

- `GET /`
- `GET /health`

### `app/config.py`

Central configuration and environment variable loading.

Responsibilities:

- Reads `.env` files if present
- Sets database, JWT, SMTP, CORS, frontend, and OpenAI settings
- Provides safe defaults for local development

This file is the main source of runtime configuration values used by the rest of the app.

### `app/db.py`

Database engine and session management.

Responsibilities:

- Creates the SQLAlchemy engine
- Defines the session factory
- Exposes the `get_db()` dependency used by routes
- Initializes tables during startup

It also includes a small compatibility migration for the `users.name` column so older databases can continue to work.

### `app/models.py`

SQLAlchemy ORM models.

Current tables:

- `users`
- `chat_sessions`
- `chat_messages`

Relationships:

- One user can have many chat sessions
- One chat session can have many chat messages

### `app/security.py`

Authentication and token logic.

Responsibilities:

- Password hashing and verification using PBKDF2
- Creating JWT access tokens
- Creating email verification tokens
- Creating password reset tokens
- Decoding and validating those tokens

Token types are separated so the app can reject a token when it is used for the wrong purpose.

### `app/email_utils.py`

SMTP email sending helpers.

Responsibilities:

- Checks whether SMTP is configured
- Sends plain-text emails for verification and password reset

If SMTP is not configured, the app still works in development and returns links in the API response.

### `app/openai_client.py`

OpenAI client factory.

Responsibilities:

- Verifies that `OPENAI_API_KEY` exists
- Creates an `OpenAI` client instance

If the API key is missing, chat requests fail early with a clear error.

### `app/routes_users.py`

User and auth routes.

Responsibilities:

- Registration
- Login
- Email verification
- Password reset request and completion
- Current user lookup

### `app/routes_chat.py`

Chat endpoints.

Responsibilities:

- Accepts user messages
- Builds chat history from stored sessions
- Calls the OpenAI Responses API
- Stores user and assistant messages
- Streams tokens using SSE for the `/chat/stream` endpoint

## Runtime Startup Workflow

When the backend starts:

1. `main.py` creates the FastAPI app.
2. `main.py` enables CORS using `ALLOWED_ORIGINS`.
3. `main.py` registers the `/chat` and `/users` routers.
4. The app lifespan handler calls `init_db()`.
5. `init_db()` imports the ORM models so SQLAlchemy registers them.
6. `Base.metadata.create_all()` creates any missing tables.
7. A compatibility check ensures the `users.name` column exists.

This startup flow is intentionally simple and beginner-friendly.

## Request Lifecycle

Most requests follow this pattern:

1. FastAPI receives the request.
2. Pydantic validates the request body.
3. Dependencies provide the database session and, when needed, the current user.
4. The route performs business logic.
5. SQLAlchemy reads or writes the database.
6. The route returns JSON, or in the streaming case, SSE events.

## Authentication Workflow

### Registration

`POST /users/register`

1. The app checks whether the email already exists.
2. A new user row is created with `is_verified=False`.
3. The password is hashed before storage.
4. A verification token is generated.
5. A frontend verification link and backend verification link are built.
6. If SMTP is configured, an email is sent.
7. If SMTP is not configured, the links are returned in the response for development.

### Email Verification

There are two verification paths:

- `POST /users/verify-email`
- `GET /users/verify-email?token=...`

Both paths decode the verification token and mark the user as verified.

### Login

`POST /users/login`

1. The user is looked up by email.
2. The password is verified against the stored hash.
3. The app blocks login if the account is not verified.
4. A JWT access token is returned.

### Protected Endpoints

Protected routes use the bearer token scheme.

The header format is:

```bash
Authorization: Bearer YOUR_ACCESS_TOKEN
```

`GET /users/me`, `POST /chat`, and `POST /chat/stream` all require a valid access token.

### Forgot Password

`POST /users/forgot-password`

1. The app looks up the user by email.
2. If the email does not exist, the response stays neutral to avoid account enumeration.
3. If the account exists, a password reset token is created.
4. A frontend reset link and backend reset link are generated.
5. An email is sent if SMTP is available.

### Reset Password

`POST /users/reset-password`

1. The reset token is decoded.
2. The target user is found.
3. The new password is hashed.
4. The stored password hash is replaced.

## Chat Workflow

### Non-Streaming Chat

`POST /chat`

1. The authenticated user is resolved.
2. The app loads or creates a chat session.
3. Recent chat history is assembled.
4. A system prompt is prepended.
5. The request is sent to the OpenAI Responses API.
6. The assistant reply is extracted from `output_text`.
7. The user message and assistant reply are stored in the database.
8. Old messages are pruned so the session stays bounded.

### Streaming Chat

`POST /chat/stream`

This route uses Server-Sent Events.

Workflow:

1. The authenticated user is resolved.
2. The session history is prepared.
3. A unique stream ID is generated.
4. The OpenAI request is started in streaming mode.
5. Incoming deltas are buffered and flushed as SSE `delta` events.
6. When the stream completes, a `done` event is emitted.
7. The final reply is stored in the database.

This endpoint is useful when the frontend wants a more responsive chat experience.

## Database Design

### `users`

Stores:

- Display name
- Email address
- Password hash
- Verification status
- Creation time

### `chat_sessions`

Stores:

- Session owner
- Session title
- Creation time
- Last update time

### `chat_messages`

Stores:

- Session reference
- Role (`user` or `assistant`)
- Message content
- Creation time

## Message History Strategy

The chat system keeps conversation context by reading the most recent messages from the current session.

Details:

- A system message is always added first
- Only the most recent turns are sent back to OpenAI
- Old messages are pruned after new messages are saved

This keeps the prompt size bounded while preserving recent context.

## Configuration Notes

Key environment variables:

- `DATABASE_URL`
- `JWT_SECRET`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_USE_TLS`
- `EMAIL_FROM`
- `APP_BASE_URL`
- `FRONTEND_URL`
- `ALLOWED_ORIGINS`

The app loads `.env` automatically if it exists in either:

- project-root `.env`

## Development Flow

A typical local workflow looks like this:

1. Create and activate a virtual environment.
2. Install dependencies.
3. Configure environment variables.
4. Start PostgreSQL.
5. Run `uvicorn main:app --reload`.
6. Open the Swagger docs at `/docs`.
7. Register a user and verify the email.
8. Log in and use the chat endpoints.

## Operational Notes

- The backend currently uses automatic table creation instead of full migrations.
- The database layer is intentionally simple, but Alembic would be a good next step if the schema grows.
- The OpenAI client is created on demand per request.
- Streaming responses are buffered so the frontend receives readable chunks instead of token-by-token noise.

## Suggested Frontend Integration Flow

For the frontend, the expected flow is:

1. User registers.
2. User receives a verification link.
3. Frontend reads the `token` query parameter.
4. Frontend calls the backend verification endpoint.
5. User logs in.
6. Frontend stores the bearer token.
7. Frontend sends authenticated requests to `/chat` or `/chat/stream`.

For password reset:

1. User requests a reset.
2. User opens the reset link.
3. Frontend reads the `token` query parameter.
4. Frontend submits the token and new password to the backend.

## Practical Example

If you are debugging a user issue, follow this order:

1. Check `DATABASE_URL`.
2. Check `JWT_SECRET`.
3. Check whether the account is verified.
4. Check `OPENAI_API_KEY`.
5. Check SMTP settings if email links are missing.
6. Check `ALLOWED_ORIGINS` if the browser blocks requests.

## Where To Look First

- Application startup issues: `main.py`, `app/db.py`, `app/config.py`
- Login and token problems: `app/security.py`, `app/routes_users.py`
- Chat errors: `app/routes_chat.py`, `app/openai_client.py`
- Email problems: `app/email_utils.py`, `app/routes_users.py`

