# How to Run — ESPC Contract Automation

How to start the web app locally and, optionally, put it on a public URL with ngrok so someone
outside your machine can open it.

The website is the FastAPI app in `backend/app/main.py`. It serves both the upload wizard and the
in-browser editor by itself — there is no separate frontend server, no Docker, and no OnlyOffice
needed for the normal app. (The OnlyOffice piece in `backend/spike/editor_server.py` is a separate
experiment, covered last.)

---

## 1. What you need (one-time)

| Thing | Status on this machine | Notes |
|---|---|---|
| Python virtual env | Already created at `backend/.venv` | Holds all dependencies (FastAPI, uvicorn, python-docx, etc.) |
| `backend/.env` | Already present | Holds `ANTHROPIC_API_KEY`. Needed only for the AI fields [22] plant description and [23] scope. The app runs fine without it — those fields just stay "needs input". |
| ngrok | Installed (`/usr/bin/ngrok`, v3) | Only needed for the public-URL step. Requires a free account + authtoken (step 3). |

If the venv ever goes missing, recreate it from `backend/`:

```bash
cd backend
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

---

## 2. Run the website locally

From the project root:

```bash
cd backend
./.venv/bin/python -m uvicorn app.main:app --port 8000
```

That is it — the site is now live on your machine.

- Open **http://localhost:8000** in a browser.
- It redirects to **http://localhost:8000/wizard** (there is no sample contract; the editor only
  opens after you upload real source files and the engine builds a session).
- Upload the source documents, fill the manual inputs, generate, then edit and download the `.docx`.

To auto-restart on code changes while developing, add `--reload`:

```bash
cd backend
./.venv/bin/python -m uvicorn app.main:app --port 8000 --reload
```

Leave this terminal running. Stop the server with **Ctrl+C**.

> The command must be run from inside `backend/` so that the `espc` package and `app` package are
> importable. Running it from the project root will fail with `ModuleNotFoundError`.

---

## 3. Make it public with ngrok

ngrok gives the locally-running app a temporary public `https://…` URL that anyone can open. The app
keeps running on your machine; ngrok just tunnels traffic to it.

### 3a. One-time: connect your ngrok account

You need a free ngrok account and its authtoken (copy it from
https://dashboard.ngrok.com/get-started/your-authtoken). Run this once per machine:

```bash
ngrok config add-authtoken <YOUR_AUTHTOKEN>
```

You only do this the first time. ngrok remembers it afterwards.

### 3b. Each time: start the tunnel

Keep the uvicorn server from step 2 running in its own terminal. In a **second** terminal:

```bash
ngrok http 8000
```

ngrok prints a line like:

```
Forwarding   https://abc123.ngrok-free.app -> http://localhost:8000
```

Share that `https://abc123.ngrok-free.app` URL. Opening it loads the wizard exactly as localhost did.

- On the free plan the URL is **random and changes every time** you restart ngrok.
- First-time visitors see an ngrok warning page; they click **Visit Site** to continue.
- The ngrok inspector at **http://localhost:4040** shows live requests — handy for debugging.

Stop the tunnel with **Ctrl+C** (the local site stays up).

### The two pieces, side by side

| Terminal | Command | Role |
|---|---|---|
| 1 | `cd backend; ./.venv/bin/python -m uvicorn app.main:app --port 8000` | Runs the actual website on port 8000 |
| 2 | `ngrok http 8000` | Exposes port 8000 to the public internet |

ngrok forwards to `localhost:8000`, so the default uvicorn binding (`127.0.0.1`) is correct — you do
**not** need `--host 0.0.0.0` for ngrok. (You would only add that to reach the app from another
device on your own LAN without ngrok.)

---

## 4. Quick checklist

1. `cd backend && ./.venv/bin/python -m uvicorn app.main:app --port 8000`
2. Open http://localhost:8000 — confirm the wizard loads.
3. (One-time) `ngrok config add-authtoken <YOUR_AUTHTOKEN>`
4. In a second terminal: `ngrok http 8000`
5. Share the printed `https://….ngrok-free.app` URL.

---

## 5. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'app'` / `'espc'` | Ran uvicorn from the wrong folder | `cd backend` first, then run the command |
| `Address already in use` on port 8000 | Another process holds 8000 | Use a different port (e.g. `--port 8001`) and run `ngrok http 8001`, or stop the other process |
| AI fields [22]/[23] stay "needs input" | No / invalid `ANTHROPIC_API_KEY` | Put a real key in `backend/.env` (copy from `.env.example`) and restart the server |
| `ERR_NGROK_4018` / authentication failed | ngrok authtoken not set | Run `ngrok config add-authtoken <token>` (step 3a) |
| Visitors hit an ngrok interstitial page | Normal on the free plan | They click "Visit Site"; or upgrade ngrok to skip it |
| ngrok URL changed since last time | Free plan URLs are ephemeral | Re-share the new URL, or reserve a static domain on a paid ngrok plan |

---

## 6. Optional — the OnlyOffice editor spike

`backend/spike/editor_server.py` is a **separate, experimental** editor that embeds the contract in
OnlyOffice. It is not the website above and needs Docker. Only run it if you are specifically testing
OnlyOffice integration:

```bash
# 1) start the OnlyOffice document server
docker run -d --name onlyoffice -p 8080:80 \
    --add-host=host.docker.internal:host-gateway \
    -e JWT_ENABLED=false onlyoffice/documentserver:latest

# 2) start the spike server, then open http://localhost:8000
cd backend
./.venv/bin/python -m spike.editor_server
```

For the normal product, ignore this section — use the app in steps 2 and 3.
