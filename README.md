# Marketing Content OS (MCOS) - SaaS Architecture

This repository contains the End-to-End SaaS application for the Autonomous Marketing Content Operating System (MCOS). 

## Architecture
The system is built on a clean service-oriented architecture prioritizing modularity and isolation between the AI engine and the SaaS operations.

* **Backend**: FastAPI (Python), PostgreSQL, Celery + Redis (Background AI Generation tasks), SQLAlchemy, Alembic.
* **Frontend**: Next.js (App Router), Tailwind CSS, `shadcn/ui`.
* **AI Engine**: The original pipeline is encapsulated inside `mcos/backend/app/ai_engine.py` and executed asynchronously via Celery. It remains a black box to the rest of the application, outputting unified `CampaignPackage` objects.

## Getting Started

### Prerequisites
* Docker & Docker Compose
* Python 3.10+
* Node.js 18+

### Setup

**1. Infrastructure Services**
Start the database (PostgreSQL), Redis queue, and ChromaDB vector store.
`cd mcos && docker-compose up -d`

**2. Backend Setup**
Create virtual env and install requirements:
`cd mcos/backend`
`python3 -m virtualenv venv`
`source venv/bin/activate`
`pip install -r requirements.txt`

Run migrations:
`alembic upgrade head`

Run the API Server:
`uvicorn app.main:app --reload --port 8000`

Run the Celery Worker (In a new terminal):
`celery -A app.celery_app worker --loglevel=info`

Run the Celery Beat Scheduler (In a new terminal):
`celery -A app.celery_app beat --loglevel=info`

**3. Frontend Setup**
`cd mcos/frontend`
`npm install`
`npm run build`
`npm start`

Navigate to `http://localhost:3000`.
