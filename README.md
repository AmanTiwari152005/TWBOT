# Tech Webbed AI Chatbot

Production-ready chatbot project with:

- Frontend: React + Vite
- Backend: Django + Django REST Framework
- AI: OpenAI API
- Email: Resend API with PDF chat transcript
- Local database: SQLite
- Production database: PostgreSQL on Render

## Project Structure

```text
frontend/
  index.html
  src/
  package.json
  .env.example

backend/
  chatbot_backend/
  chat/
  requirements.txt
  build.sh
  Procfile
  .env.example

render.yaml
README.md
```

## Local Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Local backend URL:

```text
http://127.0.0.1:8000
```

Backend `.env` variables:

```env
DJANGO_SECRET_KEY=your_local_secret_key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CORS_ALLOW_ALL_ORIGINS=False
CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_URL=

OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-6.1-terra

RESEND_API_KEY=your_resend_key
RESEND_FROM_EMAIL=Tech Webbed <support@techwebbed.com>
LEAD_NOTIFICATION_EMAIL=official.techwebbed@gmail.com
```

The backend API endpoint is:

```text
POST /chat/
```

The chat endpoint limits each IP address to 10 requests per minute and 100 per
hour, across messages, lead capture, and end-chat requests. Excess requests return
HTTP 429 with a `Retry-After` header. The frontend displays a generic error
message; the visitor can retry after the wait.

Optional backend environment variables:

```env
CHAT_BURST_RATE=10/min
CHAT_HOURLY_RATE=100/hour
THROTTLE_NUM_PROXIES=0
CHAT_MAX_BODY_BYTES=524288
```

Throttling uses Django's built-in memory cache and requires no additional service
or database migration. Counts are separate for each server worker and reset when
that worker restarts. These are approximate usage limits, not strict concurrent
request limits or DDoS protection. Visitors sharing a public IP share its allowance.

On Render (detected by its `RENDER` variable), visitors are identified by the
`CF-Connecting-IP` header, which Render's Cloudflare edge sets and visitors cannot
override. Set `CLIENT_IP_HEADER` to use another header, or to an empty value to turn
this off. Only name a header that your edge always overwrites. Without a header, the
limit uses the direct connection address, or `X-Forwarded-For` when
`THROTTLE_NUM_PROXIES` is set to the verified number of trusted proxies. Restart the
backend after changing these settings.

Every `/chat/` request must include `session_id`, a random value created by the widget.
It is the only way to reach a visitor's saved chat; `lead_id` is returned for reference
and ignored when sent. Messages are limited to 2,000 characters, transcripts to 300
messages, and request bodies to `CHAT_MAX_BODY_BYTES` (512 KB by default).

Contact numbers can be Indian mobiles, or Qatar numbers entered with `+974`.

When the frontend sends `action: "end_chat"`, the backend generates a PDF transcript and emails it to `LEAD_NOTIFICATION_EMAIL` using Resend.

The frontend also sends best-effort end-chat requests on tab close, refresh, page hide, and browser/mobile backgrounding. For hard process kills where the browser cannot send any final request, run the backend stale-session command from a scheduler:

```bash
python manage.py send_abandoned_chat_emails --minutes 3
```

## Local Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend `.env`:

```env
VITE_API_URL=http://127.0.0.1:8000
```

If `.env` points to a deployed backend, put this same setting in
`frontend/.env.development.local` to use local Django during `npm run dev`.
This ignored, development-only override leaves the production build's API URL
unchanged. Restart Vite after changing environment settings. Django's root URL
(`http://127.0.0.1:8000/`) normally returns 404; the frontend uses `POST /chat/`.

Local frontend URL:

```text
http://127.0.0.1:5173
```

### Voice typing

Click the microphone beside Send, allow microphone access, and speak. Recognized
words appear in the existing message input. Click the mic again to stop, review
or edit the text, and press Send. Voice typing never sends a message automatically.
It uses the browser's preferred language. Editing the draft manually stops
dictation so delayed speech results cannot overwrite your changes.

Voice typing uses `SpeechRecognition` / `webkitSpeechRecognition` where available.
Browser support varies, and the browser may send audio to its speech-recognition
provider and require an internet connection. Serve the deployed frontend over
HTTPS and allow microphone access. Unsupported browsers and microphone errors
retain ordinary text typing. No new application API key, audio upload endpoint,
or backend dependency is needed.

Listening stops when a message is sent, chat is closed or ended, or the page is
hidden or unloaded. The existing inactivity timer still applies. Submitted voice
text follows the same `/chat/` requests, lead capture, transcript PDF, and end-chat
email flow as typed text; unsent drafts and audio are not added to the transcript.

For WordPress embeds, add `allow="microphone"` to the iframe (see below). The
parent site's Permissions Policy must also permit microphone access for the
chatbot origin. Embedded recognition can still vary by browser; test it on the
actual site, and open the chatbot directly if the browser blocks it in an iframe.

Run the frontend voice-controller tests with `cd frontend && npm test`.

## Render Backend Deployment

1. Push the repository to GitHub.
2. In Render, create a PostgreSQL database.
3. Copy the Render PostgreSQL **Internal Database URL**.
4. Create a Render Web Service from the same GitHub repository.
5. You can deploy using `render.yaml`, or manually set:

```text
Root Directory: backend
Build Command: ./build.sh
Start Command: gunicorn chatbot_backend.wsgi:application
```

The backend build script runs:

```bash
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
```

Render backend environment variables:

```env
DATABASE_URL=your_render_postgres_internal_database_url
DJANGO_SECRET_KEY=generate_a_strong_secret_key
DEBUG=False
ALLOWED_HOSTS=your-backend-name.onrender.com
CORS_ALLOWED_ORIGINS=https://your-frontend.vercel.app,https://yourwordpresssite.com
CORS_ALLOW_ALL_ORIGINS=False
CSRF_TRUSTED_ORIGINS=https://your-frontend.vercel.app,https://yourwordpresssite.com

OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-6.1-terra

RESEND_API_KEY=your_resend_key
RESEND_FROM_EMAIL=Tech Webbed <support@techwebbed.com>
LEAD_NOTIFICATION_EMAIL=official.techwebbed@gmail.com
```

Database behavior:

```text
Local without DATABASE_URL -> SQLite at backend/db.sqlite3
Render with DATABASE_URL -> PostgreSQL
```

You do not use both databases at the same time in one environment.

## Vercel Frontend Deployment

1. Import the same GitHub repository into Vercel.
2. Set root directory to:

```text
frontend
```

3. Set build command:

```bash
npm run build
```

4. Set output directory:

```text
dist
```

5. Add Vercel environment variable:

```env
VITE_API_URL=https://your-backend-name.onrender.com
```

6. Deploy frontend.
7. Copy the final Vercel domain.
8. Add that domain to Render backend:

```env
CORS_ALLOWED_ORIGINS=https://your-frontend.vercel.app
CSRF_TRUSTED_ORIGINS=https://your-frontend.vercel.app
```

9. Redeploy or restart the Render backend after changing CORS/CSRF values.

## WordPress iframe Embed

After the Vercel frontend is live, embed it into WordPress:

```html
<iframe
  src="https://your-frontend.vercel.app"
  allow="microphone"
  style="position:fixed;right:0;bottom:0;width:420px;height:660px;border:0;z-index:999999;"
  title="Tech Webbed Chatbot"
></iframe>
```

Optional mobile CSS:

```css
@media (max-width: 480px) {
  iframe[title="Tech Webbed Chatbot"] {
    width: 100vw !important;
    height: 100vh !important;
  }
}
```

## Deployment Files

Backend:

- `backend/build.sh`
- `backend/Procfile`
- `backend/requirements.txt`
- `backend/.env.example`

Render:

- `render.yaml`

Frontend:

- `frontend/.env.example`
- `frontend/package.json`
- `frontend/vite.config.js`
