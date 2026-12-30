# Deploy

One Linux server with Docker, PostgreSQL, Node, `uv` and nginx. Run the backend
directly on the server, not in a container: it reaches previews on `127.0.0.1`.
Replace `example.com` and `example-preview.com` with your domains.

## Backend

Set these in `backend/.env`, along with the values from `.env.example`:

```
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/buildai
SECRET_KEY=<output of: openssl rand -hex 32>
PREVIEW_PUBLIC_URL=https://{port}.example-preview.com
```

On each deploy, stop the old backend first, then:

```bash
cd backend
uv sync --no-dev
uv run --no-dev alembic upgrade head
uv run --no-dev uvicorn main:app --workers 1 --proxy-headers --forwarded-allow-ips=127.0.0.1 --timeout-graceful-shutdown 30
```

- Run it from a service manager (systemd) that restarts it when it stops.
- Keep one worker: rate limits, the build queue and restart recovery need it.
- The user running it must be allowed to use Docker, which equals root access.

## nginx

Build the frontend with `npm ci && npm run build`. Add HTTPS certificates to both
servers; the preview one needs a wildcard certificate and wildcard DNS.

Previews need their own domain: AI-written code on the main domain could read the
login token. The port pattern covers only the range Docker uses for previews, so
other local services stay private.

```nginx
server {
    server_name example.com;
    root /srv/buildai/frontend/dist;

    location / {
        try_files $uri /index.html;
    }
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        # Overwrite, never append: the login limits trust this address.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}

server {
    server_name "~^(?<port>3[3-9][0-9]{3}|32[7-9][0-9]{2}|[45][0-9]{4}|60[0-9]{3})\.example-preview\.com$";

    location / {
        proxy_pass http://127.0.0.1:$port;
    }
}
```

Anyone who guesses a preview's port can open it while it runs (30 minutes).

## Keep safe

Back up PostgreSQL and the `workspace/` folder (`BUILD_WORKSPACE_DIR`).
