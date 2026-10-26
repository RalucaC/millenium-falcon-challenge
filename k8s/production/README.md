# Production deployment

Kubernetes manifests for the Millennium Falcon application.

Prod URL: `https://millenium-falcon.getwebstack.com`.

Cluster: Self hosted Kubernetes cluster.

Images: built from the production Dockerfiles ([`backend/Dockerfile.production`](../../backend/Dockerfile.production), [`frontend/Dockerfile.production`](../../frontend/Dockerfile.production)) and pushed to `registry.getwebstack.com`.

## Schema

```
browser ──https──> Traefik (ingress, TLS)
                     └─> frontend:4000   Angular SSR server; forwards /api/ to the backend
                           └─> backend:8000   Django + gunicorn
```

## Kubernetes resources

| File | What |
|---|---|
| [`namespace.yaml`](namespace.yaml) | Namespace `millenium-falcon` |
| [`sealed-backend-secrets.yaml`](sealed-backend-secrets.yaml) | `backend-secrets` (Django secret key) |
| [`backend.yaml`](backend.yaml) | Django API (deployment + service). The app database is built into the backend image |
| [`frontend.yaml`](frontend.yaml) | SSR server (deployment + service), `API_URL=http://backend:8000` |
| [`ingress.yaml`](ingress.yaml) | Routes `millenium-falcon.getwebstack.com` to the frontend service |
| [`kustomization.yaml`](kustomization.yaml) | Lists the files and sets the namespace on all of them |
