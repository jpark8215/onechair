#!/bin/bash

# Deploy OneChair to Cloud Run

set -e

PROJECT_ID=${CLOUD_RUN_PROJECT_ID}
REGION=${CLOUD_RUN_REGION:-us-central1}
BACKEND_SERVICE_NAME="onechair-backend"
FRONTEND_SERVICE_NAME="onechair-frontend"

echo "Building and deploying backend..."
gcloud builds submit --tag gcr.io/$PROJECT_ID/$BACKEND_SERVICE_NAME:latest .

echo "Deploying backend to Cloud Run..."
gcloud run deploy $BACKEND_SERVICE_NAME \
  --image gcr.io/$PROJECT_ID/$BACKEND_SERVICE_NAME:latest \
  --platform managed \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars DATABASE_URL=$DATABASE_URL \
  --set-env-vars REDIS_URL=$REDIS_URL \
  --set-env-vars SUPABASE_URL=$SUPABASE_URL \
  --set-env-vars SUPABASE_SERVICE_ROLE_KEY=$SUPABASE_SERVICE_ROLE_KEY \
  --set-env-vars STRIPE_SECRET_KEY=$STRIPE_SECRET_KEY \
  --set-env-vars STRIPE_WEBHOOK_SECRET=$STRIPE_WEBHOOK_SECRET \
  --set-env-vars STRIPE_CLIENT_ID=$STRIPE_CLIENT_ID \
  --set-env-vars TWILIO_ACCOUNT_SID=$TWILIO_ACCOUNT_SID \
  --set-env-vars TWILIO_AUTH_TOKEN=$TWILIO_AUTH_TOKEN \
  --set-env-vars TWILIO_MESSAGING_SERVICE_SID=$TWILIO_MESSAGING_SERVICE_SID \
  --set-env-vars GOOGLE_CLOUD_PROJECT=$GOOGLE_CLOUD_PROJECT \
  --set-env-vars GEMINI_MODEL=$GEMINI_MODEL \
  --set-env-vars GOOGLE_CLIENT_ID=$GOOGLE_CLIENT_ID \
  --set-env-vars GOOGLE_CLIENT_SECRET=$GOOGLE_CLIENT_SECRET \
  --set-env-vars GOOGLE_REDIRECT_URI=$GOOGLE_REDIRECT_URI \
  --set-env-vars GOOGLE_MAPS_API_KEY=$GOOGLE_MAPS_API_KEY \
  --set-env-vars ENCRYPTION_KEY=$ENCRYPTION_KEY \
  --set-env-vars APP_URL=$APP_URL \
  --set-env-vars FRONTEND_URL=$FRONTEND_URL

BACKEND_URL=$(gcloud run services describe $BACKEND_SERVICE_NAME --region $REGION --format 'value(status.url)')

echo "Building and deploying frontend..."
gcloud builds submit --tag gcr.io/$PROJECT_ID/$FRONTEND_SERVICE_NAME:latest .

echo "Deploying frontend to Cloud Run..."
gcloud run deploy $FRONTEND_SERVICE_NAME \
  --image gcr.io/$PROJECT_ID/$FRONTEND_SERVICE_NAME:latest \
  --platform managed \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars VITE_API_URL=$BACKEND_URL

FRONTEND_URL=$(gcloud run services describe $FRONTEND_SERVICE_NAME --region $REGION --format 'value(status.url)')

echo "Deployment complete!"
echo "Backend URL: $BACKEND_URL"
echo "Frontend URL: $FRONTEND_URL"
