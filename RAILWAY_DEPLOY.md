# Deploy on Railway (from GitHub)

1. Push this project to a GitHub repo (never push `.env` or `*.db`).
2. https://railway.com -> Login with GitHub -> **New Project** -> **Deploy from GitHub repo** -> pick the repo.
   Railway finds the `Dockerfile` and builds it (frontend + backend in one service).
3. Open the service -> **Variables** -> add:
   | Name | Value |
   | --- | --- |
   | `GROQ_API_KEY` | your Groq key |
   | `DISASTERMESH_MODEL` | `openai/gpt-oss-120b` (or `openai/gpt-oss-20b`) |
   | `DISASTERMESH_INVITE_CODE` | a long random code you give only to friends |
   | `DISASTERMESH_DB` | `/data/disastermesh.db` |
   (no GROQ key? use `DISASTERMESH_DEMO` = `1` for offline sample agents)
4. **Volume** (keeps accounts/incidents across restarts): service -> right-click / **+ New** -> **Volume**
   -> mount path `/data`. Without a volume the database is erased on every redeploy.
5. **Settings -> Networking -> Generate Domain**. Open the link, create the first account
   (it becomes admin) using your invite code, then share the link + code with your friend.

Notes
- Railway sets `PORT` itself; the Dockerfile already uses it.
- Changing variables triggers a redeploy. Logs: service -> Deployments -> View logs.
- Every incident run spends your Groq quota; keep the invite code private.
- Check Railway's current pricing/free-trial limits and whether volumes are included in your plan.
