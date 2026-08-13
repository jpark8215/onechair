# Deployment Guide

This guide covers deploying OneChair to production and local Docker testing.

## Local Docker Testing

For testing the application locally using Docker:

### 1. Set up environment

```bash
cp .env.example .env
# Fill in Supabase, Stripe, Google, and generate encryption key:
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Set up database

Run `supabase_schema.sql` in your Supabase SQL Editor to create all tables.

**Note:** If you have an existing database, run these migration commands to update the schema:
```sql
-- Remove default from stylists.timezone
ALTER TABLE stylists ALTER COLUMN timezone DROP DEFAULT;

-- Replace service_id FK with service_name in appointments
ALTER TABLE appointments DROP CONSTRAINT fk_appointments_service;
ALTER TABLE appointments DROP COLUMN service_id;
ALTER TABLE appointments ADD COLUMN service_name VARCHAR;

-- Update any existing NULL timezone values
UPDATE stylists SET timezone = 'America/Chicago' WHERE timezone IS NULL;
```

### 3. Run with Docker

```bash
docker compose -f infra/docker/docker-compose.yml up --build
```

This will start:
- Backend: http://localhost:8000
- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs

The Docker setup includes both backend and frontend services with hot-reload enabled for development.

**Background Services:**
The backend automatically starts a background calendar sync service that:
- Syncs Google Calendar events every 1 minute
- Detects calendar changes (cancellations, rescheduling)
- Updates appointment status automatically
- Requires Google Calendar OAuth to be configured

### 4. Test webhooks with ngrok

For testing Stripe webhooks locally:

```bash
ngrok http 8000
```

Use the ngrok URL for:
- `APP_URL` in `.env`
- Stripe webhook URL (e.g., `https://your-ngrok-url.ngrok-free.app/api/webhooks/stripe`)
- Google OAuth redirect URI

**Stripe Webhook Setup for Local Development:**
1. Go to Stripe Dashboard → Webhooks → Add endpoint
2. Endpoint URL: Your ngrok URL + `/api/webhooks/stripe`
3. Select events: `checkout.session.completed`
4. Copy the webhook signing secret to `STRIPE_WEBHOOK_SECRET` in `.env`

## Production Deployment

### Prerequisites

- VPS with SSH access (Docker deployment requires VPS)
- Domain name configured
- Supabase project
- Google Cloud project (for Gemini API and Google Calendar)
- Stripe Connect platform account

### Google Cloud Setup

The application uses Google Cloud services which require initial setup:

1. **Google AI Studio (Gemini API)**:
   - Go to [Google AI Studio](https://aistudio.google.com)
   - Create an API key for Gemini
   - Add `GOOGLE_AI_STUDIO_API_KEY` to your `.env` file

2. **Google Calendar API**:
   - Go to [Google Cloud Console](https://console.cloud.google.com)
   - Create a project or use existing
   - Enable Google Calendar API
   - Create OAuth 2.0 credentials (Web application)
   - Add your domain to authorized redirect URIs
   - Add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to your `.env` file

## Option 1: Docker Deployment (Recommended)

This approach runs the application in Docker containers with Supabase for the database.

### 1. SSH into your Hostinger VPS

```bash
ssh user@your-vps-ip
```

### 2. Install Docker and Docker Compose

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-plugin
sudo systemctl start docker
sudo systemctl enable docker
```

Add your user to docker group:
```bash
sudo usermod -aG docker $USER
# Log out and back in for this to take effect
```

### 3. Clone repository

```bash
cd /var/www
git clone <your-repo-url> onechair
cd onechair
```

### 4. Configure environment

```bash
cp .env.example .env
nano .env
```

Update the following variables:
- `DATABASE_URL` - Use your Supabase connection string: `postgresql+psycopg2://postgres:[YOUR-SUPABASE-PASSWORD]@db.your-project.supabase.co:5432/postgres`
- `SUPABASE_URL` - Your Supabase project URL: `https://your-project.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY` - Your Supabase service role key
- `SUPABASE_ANON_KEY` - Your Supabase anon key
- `APP_URL` - Your domain (e.g., `https://yourdomain.com`)
- `FRONTEND_URL` - Your domain
- `DEFAULT_TIMEZONE` - Default timezone for new stylists (default: America/Chicago)
- `ENCRYPTION_KEY` - For encrypting stylist credentials in database
- `GOOGLE_AI_STUDIO_API_KEY` - Your Google AI Studio API key for Gemini
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` - Platform OAuth credentials (for Google Calendar OAuth flows)
- `STRIPE_CLIENT_ID` / `STRIPE_PLATFORM_SECRET_KEY` - Stripe Connect platform credentials
- `STRIPE_WEBHOOK_SECRET` - Your Stripe webhook secret
- `PLATFORM_FEE_PERCENT` - Platform fee percentage (default 0.10 for 10%)

**Note:** Individual stylists configure their own Google Calendar via OAuth flow and Stripe via embedded onboarding. The environment variables only contain platform-level credentials needed for these flows.

**Stripe Webhook Setup:**
After deployment, set up your Stripe webhook:
1. Go to Stripe Dashboard → Webhooks → Add endpoint
2. Endpoint URL: `https://yourdomain.com/api/webhooks/stripe`
3. Select events: `checkout.session.completed`
4. Copy the webhook signing secret to `STRIPE_WEBHOOK_SECRET` in `.env`

**Google Calendar Webhook Setup:**
After deployment, set up Google Calendar webhooks for real-time sync:
1. The application will automatically set up webhooks when stylists connect their Google Calendar
2. Webhook endpoint: `https://yourdomain.com/api/webhooks/calendar`
3. This enables instant synchronization when calendar events are modified
4. The background sync service (1-minute interval) provides additional backup sync

### 5. Build and start containers

```bash
docker compose -f infra/docker/docker-compose.yml up -d --build
```

### 6. Set up database schema

Run the Supabase schema SQL file in your Supabase project:
1. Go to Supabase Dashboard → SQL Editor
2. Open `supabase_schema.sql` from the repository
3. Execute the SQL to create all tables

**Note:** If you have an existing database, run these migration commands to update the schema:
```sql
-- Remove default from stylists.timezone
ALTER TABLE stylists ALTER COLUMN timezone DROP DEFAULT;

-- Replace service_id FK with service_name in appointments
ALTER TABLE appointments DROP CONSTRAINT fk_appointments_service;
ALTER TABLE appointments DROP COLUMN service_id;
ALTER TABLE appointments ADD COLUMN service_name VARCHAR;

-- Update any existing NULL timezone values
UPDATE stylists SET timezone = 'America/Chicago' WHERE timezone IS NULL;
```

### 7. Configure Nginx reverse proxy

```bash
sudo nano /etc/nginx/sites-available/onechair
```

Add this content:
```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    # Frontend (React app)
    location / {
        proxy_pass http://localhost:5173;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Backend API
    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Public booking endpoints
    location /book/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site:
```bash
sudo ln -s /etc/nginx/sites-available/onechair /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 8. Set up SSL with Let's Encrypt

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

### 9. Docker management commands

View logs:
```bash
docker compose -f infra/docker/docker-compose.yml logs -f
```

Restart services:
```bash
docker compose -f infra/docker/docker-compose.yml restart
```

Update and rebuild:
```bash
git pull
docker compose -f infra/docker/docker-compose.yml up -d --build
```

Stop services:
```bash
docker compose -f infra/docker/docker-compose.yml down
```

## Option 2: Traditional VPS Deployment (Without Docker)

This approach installs Python and dependencies directly on the server.

### 1. SSH into your Hostinger VPS

```bash
ssh user@your-vps-ip
```

### 2. Install system dependencies

```bash
sudo apt update
sudo apt install -y python3.11 python3-pip python3-venv postgresql-client nginx
```

### 3. Clone repository

```bash
cd /var/www
git clone <your-repo-url> onechair
cd onechair
```

### 4. Set up Python virtual environment

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install poetry
```

### 5. Install dependencies

```bash
cd backend
poetry install
cd ../frontend
npm install
npm run build
```

### 6. Configure environment

```bash
cp .env.example .env
nano .env
```

Update the following variables:
- `DATABASE_URL` - Use your Supabase connection string: `postgresql+psycopg2://postgres:[YOUR-SUPABASE-PASSWORD]@db.your-project.supabase.co:5432/postgres`
- `SUPABASE_URL` - Your Supabase project URL: `https://your-project.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY` - Your Supabase service role key
- `SUPABASE_ANON_KEY` - Your Supabase anon key
- `APP_URL` - Your domain (e.g., `https://yourdomain.com`)
- `FRONTEND_URL` - Your domain
- `DEFAULT_TIMEZONE` - Default timezone for new stylists (default: America/Chicago)
- `ENCRYPTION_KEY` - For encrypting stylist credentials in database
- `GOOGLE_AI_STUDIO_API_KEY` - Your Google AI Studio API key for Gemini
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` - Platform OAuth credentials (for Google Calendar OAuth flows)
- `STRIPE_CLIENT_ID` / `STRIPE_PLATFORM_SECRET_KEY` - Stripe Connect platform credentials
- `STRIPE_WEBHOOK_SECRET` - Your Stripe webhook secret
- `PLATFORM_FEE_PERCENT` - Platform fee percentage (default 0.10 for 10%)

**Note:** Individual stylists configure their own Google Calendar via OAuth flow and Stripe via embedded onboarding. The environment variables only contain platform-level credentials needed for these flows.

### 7. Set up database schema

Run the Supabase schema SQL file in your Supabase project:
1. Go to Supabase Dashboard → SQL Editor
2. Open `supabase_schema.sql` from the repository
3. Execute the SQL to create all tables

### 8. Install and configure frontend serving

For production, you'll need to serve the built React frontend. Install a simple HTTP server:

```bash
sudo apt install -y npm
cd /var/www/onechair/frontend
npm install
npm run build
sudo npm install -g serve
```

Create a systemd service for the frontend:

```bash
sudo nano /etc/systemd/system/onechair-frontend.service
```

Add this content:
```ini
[Unit]
Description=OneChair Frontend
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/onechair/frontend
Environment="PATH=/usr/bin"
ExecStart=/usr/bin/serve -s build -l 5173
Restart=always

[Install]
WantedBy=multi-user.target
```

Start the frontend service:
```bash
sudo systemctl start onechair-frontend
sudo systemctl enable onechair-frontend
```

### 10. Install and configure Gunicorn

```bash
pip install gunicorn
```

Create systemd service file:
```bash
sudo nano /etc/systemd/system/onechair.service
```

Add this content:
```ini
[Unit]
Description=OneChair API
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/onechair/backend
Environment="PATH=/var/www/onechair/venv/bin"
ExecStart=/var/www/onechair/venv/bin/gunicorn app.main:app --workers 3 --bind unix:onechair.sock
Restart=always

[Install]
WantedBy=multi-user.target
```

Start the service:
```bash
sudo systemctl start onechair
sudo systemctl enable onechair
```

### 9. Configure Nginx

```bash
sudo nano /etc/nginx/sites-available/onechair
```

Add this content:
```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    # Frontend (React app)
    location / {
        proxy_pass http://localhost:5173;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Backend API
    location /api/ {
        proxy_pass http://unix:/var/www/onechair/backend/onechair.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Public booking endpoints
    location /book/ {
        proxy_pass http://unix:/var/www/onechair/backend/onechair.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site:
```bash
sudo ln -s /etc/nginx/sites-available/onechair /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 12. Set up SSL with Let's Encrypt

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

## Option 3: Shared Hosting (cPanel)

**Note:** Shared hosting is not recommended for this application due to:
- Background calendar sync service requirements
- Real-time webhook processing
- Multiple service dependencies (backend + frontend)
- Consider VPS or Docker deployment instead

### 1. Upload files

Use File Manager or FTP to upload the `backend` folder to `public_html`.

### 2. Set up Python application

1. Go to cPanel > Setup Python App
2. Create application:
   - Python version: 3.11
   - Application root: `onechair`
   - Application URL: `/`
   - Application startup file: `app/main.py`
   - Application entry point: `app:app`

### 3. Install dependencies

In the Python App setup, add requirements from `pyproject.toml` or use the terminal:
```bash
cd ~/onechair
pip install poetry
poetry install
```

### 4. Configure environment

Create `.env` file in the application directory with your variables.

### 5. Set up database schema

Run the Supabase schema SQL file in your Supabase project:
1. Go to Supabase Dashboard → SQL Editor
2. Open `supabase_schema.sql` from the repository
3. Execute the SQL to create all tables

### 6. Configure webhooks

For Twilio and Stripe webhooks, you'll need to set up the URLs:
- Twilio SMS webhook: `https://yourdomain.com/webhooks/sms`
- Stripe webhook: `https://yourdomain.com/webhooks/stripe`

## Localhost Testing

For local development, you can test webhooks using ngrok:

```bash
# Install ngrok
# Windows: Download from https://ngrok.com/download

# Start ngrok
ngrok http 8000

# Use the ngrok URL for:
# - APP_URL in .env
# - Twilio webhook URL
# - Stripe webhook URL
# - Google OAuth redirect URI
```

## Webhook Configuration

### Twilio

1. Go to Twilio Console > Messaging > Settings
2. Set webhook URL to: `https://yourdomain.com/webhooks/sms`
3. For local testing: use ngrok URL

### Stripe

1. Go to Stripe Dashboard > Developers > Webhooks
2. Add endpoint: `https://yourdomain.com/webhooks/stripe`
3. Copy the webhook secret to `STRIPE_WEBHOOK_SECRET` in `.env`

### Google OAuth

1. Go to Google Cloud Console > Credentials
2. Add authorized redirect URI: `https://yourdomain.com/auth/google/callback`
3. For local testing: use ngrok URL

## Troubleshooting

### Docker deployment

Check container status:
```bash
docker compose -f infra/docker/docker-compose.yml ps
```

View logs:
```bash
docker compose -f infra/docker/docker-compose.yml logs -f backend
```

Restart services:
```bash
docker compose -f infra/docker/docker-compose.yml restart
```

Rebuild after code changes:
```bash
docker compose -f infra/docker/docker-compose.yml up -d --build
```

### Traditional VPS deployment

Check service status:
```bash
sudo systemctl status onechair
```

View logs:
```bash
sudo journalctl -u onechair -f
```

Restart service:
```bash
sudo systemctl restart onechair
```

### Common to both

Check Nginx errors:
```bash
sudo tail -f /var/log/nginx/error.log
```
