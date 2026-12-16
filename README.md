# Docker Compose Multi-Container Application - jira_story

This project demonstrates a simple containerized application using **Docker Compose**, consisting of:

- **Nginx** as a reverse proxy
- **Python API** backend service
- **MySQL** database

## Project Structure

```text
AC
.
├── .gitignore
├── MYSQL_ROOT_PASSWORD_FILE
├── README.md
├── api
│   ├── Dockerfile
│   └── api.py
├── compose.override.yaml
├── compose.yaml
├── db.env
├── db.env.example
├── init.sql
└── web
    ├── Dockerfile
    └── default.conf
```

---

# Architecture Overview

```text
Browser
   │
   ▼
Nginx (web)
 Port 8080 → 80
   │
   ▼
Python API (api)
 Port 5000
   │
   ▼
MySQL Database (db)
```

The Nginx container receives incoming requests and forwards API requests to the backend Python service. The API service depends on MySQL and exposes a health endpoint used by Docker health checks.

---

# Web Service

## Dockerfile

```dockerfile
FROM nginx:1.26.2-alpine
COPY default.conf /etc/nginx/conf.d/default.conf
```

### Explanation

- Uses the lightweight `nginx:1.26.2-alpine` image.
- Replaces the default Nginx configuration with a custom configuration.
- The custom configuration is copied into:

```text
/etc/nginx/conf.d/default.conf
```

which is where Nginx stores server configuration files.

---

## Nginx Configuration

### default.conf

```nginx
server {
    listen 80;

    location /api/ {
        proxy_pass http://api:5000;
        proxy_set_header Host $host;
    }
}
```

### Explanation

The Nginx server:

- Listens on port **80**
- Acts as a **reverse proxy**
- Forwards requests beginning with `/api/` to the API container

For example:

```text
/api/health
```

is forwarded to:

```text
http://api:5000/api/health
```

Docker Compose provides internal DNS resolution, allowing Nginx to reach the API container using the hostname:

```text
api
```

which corresponds to the service name defined in `compose.yaml`.

---

# API Service

## Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /api

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

COPY api.py .

EXPOSE 5000

CMD ["python","-u","api.py"]
```

### Explanation

The API image:

- Uses the official Python 3.12 slim image
- Sets `/api` as the working directory
- Installs `curl` for health checks
- Copies the application source code into the container
- Exposes port `5000`
- Starts the application using:

```bash
python -u api.py
```

The `-u` option enables unbuffered output so logs appear immediately in Docker logs.

---

# Python Application

## api.py

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/health":
            self.send_error(404)
            return

        body = json.dumps({"status": "ok"}).encode()

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        self.wfile.write(body)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 5000), Handler).serve_forever()
```

### Explanation

The API uses Python's built-in `http.server` module to handle HTTP requests.

### Available Endpoint

```http
GET /api/health
```

Response:

```json
{
  "status": "ok"
}
```

### Behavior

| Request | Result |
|----------|----------|
| `/api/health` | HTTP 200 |
| Any other path | HTTP 404 |

The application listens on:

```text
0.0.0.0:5000
```

and uses `ThreadingHTTPServer` to allow multiple requests to be processed concurrently.

Nginx acts as a reverse proxy, forwarding requests beginning with `/api/` to the Python API service.

---

# Docker Compose Configuration

## compose.yaml

This file defines three services:

### web

```yaml
web:
  build: ./web
  ports:
    - "8080:80"
  depends_on:
    api:
      condition: service_healthy
```

#### Explanation

Maps:

```text
localhost:8080
        ↓
container:80
```

The web service starts only after the API service becomes healthy.

---

### api

```yaml
api:
  build: ./api

  depends_on:
    db:
      condition: service_healthy

  healthcheck:
    test: ["CMD","curl","-f","http://localhost:5000/api/health"]
    interval: 10s
    timeout: 3s
    retries: 5
    start_period: 5s
```

#### Explanation

The API service starts only after MySQL becomes healthy.

Docker periodically checks:

```text
http://localhost:5000/api/health
```

A successful response marks the container as healthy.

---

### db

```yaml
db:
  image: mysql:8.4
  container_name: jira_story-db

  env_file:
    - db.env

  environment:
    MYSQL_ROOT_PASSWORD_FILE: /run/secrets/MYSQL_ROOT_PASSWORD

  secrets:
    - MYSQL_ROOT_PASSWORD

  volumes:
    - db_data:/var/lib/mysql
    - ./init.sql:/docker-entrypoint-initdb.d/init.sql:ro

  healthcheck:
    test: ["CMD","mysqladmin","ping","-h","localhost"]
    interval: 10s
    timeout: 5s
    retries: 5
    start_period: 10s
```

#### Explanation

The database service uses **MySQL 8.4**.

##### Environment Configuration

```yaml
env_file:
  - db.env
```

Loads environment variables from:

```text
db.env
```

##### Secret Management

```yaml
environment:
  MYSQL_ROOT_PASSWORD_FILE: /run/secrets/MYSQL_ROOT_PASSWORD
```

Docker secrets are used instead of hard-coding sensitive passwords.

```yaml
secrets:
  - MYSQL_ROOT_PASSWORD
```

##### Persistent Storage

```yaml
volumes:
  - db_data:/var/lib/mysql
```

Database data survives container recreation.

##### Database Initialization

```yaml
- ./init.sql:/docker-entrypoint-initdb.d/init.sql:ro
```

MySQL automatically executes initialization scripts found in:

```text
/docker-entrypoint-initdb.d/
```

when the database is first created.

##### Health Check

```yaml
healthcheck:
  test: ["CMD","mysqladmin","ping","-h","localhost"]
```

Verifies that MySQL is ready to accept connections.

---

# Docker Interview Notes

Understanding the difference between these concepts is a common DevOps interview topic.

## depends_on

Controls container startup order.

```yaml
depends_on:
```

Without health checks, Docker only waits for the container process to start.

---

## condition: service_healthy

```yaml
condition: service_healthy
```

Docker waits until the dependency's health check succeeds before starting the next service.

---

## start_period

```yaml
start_period: 5s
```

Provides a startup grace period.

During this time:

- Failed health checks are ignored.
- Retry counters do not increase.
- Useful for applications that need extra startup time.

### Important

`start_period` does not change service dependencies.

It only changes how health check failures are handled during startup.

---

# Volumes vs Secrets vs Environment Variables

## Volumes

Used for persistent storage.

```yaml
volumes:
```

Examples:

- Database files
- Uploaded files
- Application data

Containers can be deleted without losing the stored data.

---

## Secrets

Used to store sensitive information securely.

```yaml
secrets:
```

Examples:

- Passwords
- API tokens
- Certificates

---

## Environment Variables

Used for runtime configuration.

```yaml
environment:
```

Examples:

- Application settings
- Database hostnames
- Feature flags

---

## env_file

Loads environment variables from an external file.

```yaml
env_file:
```

Example:

```yaml
env_file:
  - db.env
```

Benefits:

- Easier configuration management
- Keeps compose files cleaner
- Simplifies environment-specific deployment

---

# compose.yaml vs compose.override.yaml

## compose.yaml

Contains the primary application configuration and is shared across all environments.

## compose.override.yaml

Contains local development customizations.

A common use case is exposing MySQL to localhost:

```yaml
services:
  db:
    ports:
      - "3306:3306"
```

This allows developers to:

- Connect with MySQL Workbench
- Execute queries locally
- Verify database state
- Perform integration testing

Docker Compose automatically merges `compose.override.yaml` with `compose.yaml`.

---

# Database Initialization Script

## init.sql

```sql
USE board;

CREATE TABLE IF NOT EXISTS board (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    board_num INT NOT NULL
);
```

### Explanation

This script:

1. Selects the `board` database.
2. Creates the `board` table if it does not already exist.

### Table Structure

| Column | Type | Description |
|----------|----------|----------|
| id | INT | Primary Key |
| name | VARCHAR(100) | Board Name |
| board_num | INT | Board Number |

The script is automatically executed when MySQL initializes for the first time.

---

# Volumes and Secrets Definitions

```yaml
volumes:
  db_data:

secrets:
  MYSQL_ROOT_PASSWORD:
    file: ./MYSQL_ROOT_PASSWORD_FILE
```

### Explanation

#### Volume

```yaml
db_data:
```

Stores MySQL data outside the container lifecycle.

#### Secret

```yaml
MYSQL_ROOT_PASSWORD
```

Loads the root password securely from:

```text
MYSQL_ROOT_PASSWORD_FILE
```

instead of storing it directly in source code.

---

# Running the Project

Build and start all containers:

```bash
docker compose up --build
```

Run in detached mode:

```bash
docker compose up -d --build
```

View running containers:

```bash
docker compose ps
```

Check logs:

```bash
docker compose logs -f
```

Test the API endpoint:

```bash
curl http://localhost:8080/api/health
```

Expected response:

```json
{
  "status": "ok"
}
```

---

# Key DevOps Interview Takeaways

✅ `depends_on` controls startup order.

✅ `condition: service_healthy` waits until a service passes its health check.

✅ `start_period` provides a startup grace period and does not change dependencies.

✅ Volumes persist data after containers are destroyed.

✅ Secrets securely store sensitive information.

✅ `env_file` externalizes environment variables for easier configuration management.

✅ Docker Compose provides built-in service discovery through service-name DNS resolution.




# GitHub Actions CI Pipeline

This project uses GitHub Actions to automatically validate, test, and publish Docker images.

## Workflow Location

`.github/workflows/ci.yml`

## Trigger Events

The workflow runs when:

- A Pull Request is opened or updated against the `main` branch.
- Code is pushed to the `main` branch.
- The workflow is manually triggered using `workflow_dispatch`.

## Pipeline Stages

### 1. Validate Docker Compose

The `validate` job verifies that the Docker Compose configuration is valid.

**Command executed:**

```bash
docker compose config --quiet
```

This step ensures that the Compose file contains no syntax or configuration errors before deployment.

---

### 2. Smoke Test

The `smoke` job starts all services and checks that the application is healthy.

**Commands executed:**

```bash
docker compose up -d --build --wait
```

```bash
curl -f http://localhost:8080/api/health
```

The health endpoint must return a successful response.

The environment is cleaned up afterwards using:

```bash
docker compose down -v
```

---

### 3. Push Docker Image

The `push-image` job runs only when changes are merged into the `main` branch.

This job:

1. Logs in to Docker Hub using GitHub Secrets.
2. Builds the API image.
3. Pushes the image to Docker Hub.

**Image tag format:**

```text
<dockerhub-username>/jira-api:<github-sha>
```

**Example:**

```text
tianyuanliu666/jira-api:4c83c477f4e1718c
```

This provides a unique image version for every commit.

---

## Secrets

The following GitHub Secrets are required:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

**Configuration Location:**

```text
Your Repository
    ↓
Settings
    ↓
Secrets and variables
    ↓
Actions
```

Sensitive credentials are never stored in the repository.

---

## Branch Protection

The `main` branch is protected by GitHub Branch Protection Rules.

**Configuration Location:**

```text
Settings
    ↓
Branches
    ↓
Add Branch Protection Rule
```

**Requirements:**

- Pull Requests must be used for merging.
- CI checks must pass before merging.
- Direct pushes to `main` are restricted.

---

## CI Workflow Diagram

```text
       Pull Request / Push
                |
                v
        Validate Compose
                |
                v
           Smoke Test
                |
                v
           Push Image
        (main branch only)
```

