# Perera Lab BioPortal Portfolio Snapshot

This repository is a sanitized portfolio version of a full-stack bioinformatics web application I built for lab-group use. The working project is intended to give authorized lab members a browser-based way to upload genomics files, run common command-line workflows, track queued jobs, and download reproducible outputs after server deployment.

This public snapshot is meant for technical review of the application architecture and implementation style. It does not include research datasets, user uploads, local databases, secrets, deployment credentials, large tool binaries, or private lab outputs.

## What It Shows

- Django 5.2 and Django REST Framework backend
- React and Vite frontend with a lab-portal interface
- Email registration, email confirmation, password reset, JWT/session handling, and session timeout support
- Chunked upload API with file validation before jobs run
- Celery and Redis background job execution
- PostgreSQL-backed Docker Compose development environment
- Nginx reverse proxy configured for large uploads
- Registry-driven workflow definitions for genomics tools
- Audit logging and retention cleanup tasks
- API documentation through DRF Spectacular
- Test coverage for tool registry, validators, API behavior, and command builders

## Bioinformatics Workflows Represented

The codebase includes browser-facing workflow definitions for:

- PLINK 1.9 and PLINK 2.0 genotype QC, association, PCA, LD, scoring, and format conversion tasks
- GCTA complex-trait modeling workflows
- Beagle phasing and imputation workflows
- FLARE local ancestry inference workflows
- GWAS and TWAS-oriented association study workflows
- Variant-calling workflow stages
- RNA-seq QC, quantification, and differential-expression workflow surfaces

The executable third-party tools themselves are intentionally not included.

## Architecture

```text
perera-bioportal-portfolio/
├── .env.example
├── docker-compose.yml
├── infra/
│   └── nginx/default.conf
├── backend/
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── manage.py
│   ├── requirements.txt
│   ├── bioportal/
│   ├── accounts/
│   ├── audit/
│   ├── common/
│   ├── jobs/
│   ├── tools/
│   └── tests/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.js
│   └── src/
└── scripts/
```

## Sanitization Notes

Removed from this portfolio snapshot:

- `.env` and all runtime secrets
- SQLite databases and generated validation databases
- Research data, uploaded files, generated media, and job outputs
- Local validation artifacts
- Third-party tool archives and local binary folders
- Node modules, frontend builds, caches, and temporary files
- Machine-specific paths from the working README

The included `.env.example` contains placeholder values only. Any local run requires generating a new Django secret key and adding locally installed tool paths.

## Local Review

This snapshot is source code for portfolio review, not a hosted public service. To inspect the application locally:

```bash
cp .env.example .env
```

Generate a fresh local-only Django secret key:

```bash
python - <<'PY'
from django.core.management.utils import get_random_secret_key
print(get_random_secret_key())
PY
```

Paste the generated value into `DJANGO_SECRET_KEY` in `.env`, then start the Docker stack:

```bash
docker compose up --build
```

Local URLs:

- Frontend: `http://localhost:3000`
- API gateway: `http://localhost:8080`
- API docs: `http://localhost:8080/api/docs/`
- Local email inbox: `http://localhost:8025`

Tool binaries should be installed locally under a gitignored `tool-bin/` folder or mapped through environment variables. Large binaries and external tool distributions are not stored in this repository.

## Important Limits

This repository is not a production deployment and should not be used to process real participant, patient, controlled-access, unpublished, or otherwise sensitive genomic data. Production deployment would require institutional review of authentication, authorization, network controls, storage, audit logging, data retention, backups, monitoring, and approved server configuration.

This is not an official Northwestern University release or endorsement. It is a personal portfolio snapshot of application engineering work.

## Repository Status

Source available for portfolio review only. No open-source license is granted. See `NOTICE.md`.
