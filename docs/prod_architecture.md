# Production Architecture (target)

This describes where the backend's app database should live in production. It is a target, not the current setup. For now, `docs/implementation-plan.md` (B2) builds `db.sqlite3` into the Docker image at build time.

## Note: app database in an init container and a separate volume

In production, the app database (`db.sqlite3`: `META`, `ROUTES`, `PATHS`, `PATH_STOPS`, `PATH_DAYS`) should **not** be baked into the image. Instead:

1. **Init container builds the database.** An init container in the backend pod runs `python manage.py init_odds`. It uses the same image as the server and reads `input/millennium-falcon.json` and `input/universe.db`. It writes `db.sqlite3` to a separate volume.
2. **Separate volume holds the database.** The volume is mounted read-write in the init container and **read-only** in the server containers (`ODDS_SKIP_INIT=1`, so the servers only read it).
3. **Available on multiple nodes.** Several replicas may run on different nodes, so the volume must be readable from all of them. That means a `ReadOnlyMany` or `ReadWriteMany` volume (e.g. NFS, a CSI driver with RWX support, or a cloud file share). A `ReadWriteOnce` volume can only be attached to one node and does not work for multi-node replicas.

### Why

- **Data updates without a rebuild:** a new `universe.db` or config only needs the init job to run again, not a new image.
- **One build of the database** for all replicas, instead of one per pod.
- **Several nodes** can serve the same, consistent data.

### Points to handle when moving to this setup

- **Only one writer:** run the build once per data change (a Kubernetes `Job`, or an init container in a single-replica "builder" deployment), not in every replica's init container. Otherwise replicas starting at the same time write the same file concurrently.
- **Atomic switch:** write the new database to a temporary file on the volume and rename it over `db.sqlite3` when complete. Readers then see either the old or the new file, never a half-written one. Servers pick it up on restart.
- **Config consistency:** requests take the autonomy, departure and arrival from `META` (`db.load_meta()`), not from the server's config JSON, so the servers always use the config the database was built from and do not need `input/` at runtime. A missing or incomplete database makes `POST /api/odds` answer 500 and `GET /api/healthz` answer 503.
- **Read-only mount:** SQLite opened with `mode=ro` on a read-only mount needs the default `DELETE` journal mode (no WAL), as in the implementation plan.
- **Network file systems:** SQLite file locking is unreliable on some network file systems. That is fine here because servers only read, and the single writer publishes by rename.

## Current deployment files

`backend/.gws/k8s/deployment.yaml` currently runs one replica with no volume, and `backend/.gws/Dockerfile` runs `runserver`. The image-baked database from the implementation plan works with that as is. The setup above needs a volume, a `PersistentVolumeClaim` with RWX/ROX access, the init job and a production server command.
