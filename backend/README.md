# OneChair Backend

FastAPI backend for OneChair AI Messaging Receptionist.

## Setup

1. Install dependencies:
   ```bash
   poetry install
   ```

2. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env with your values
   ```

3. Run migrations:
   ```bash
   alembic upgrade head
   ```

4. Run development server:
   ```bash
   uvicorn app.main:app --reload
   ```

## Testing

```bash
pytest
```

## Code Quality

```bash
ruff check .
mypy app/
black app/
```
