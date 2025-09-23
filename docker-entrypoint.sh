#!/bin/bash
set -e

# Function to log messages
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

log "Starting Naebak Notifications Service..."

# Set default values for environment variables
export PORT=${PORT:-8080}
export FLASK_ENV=${FLASK_ENV:-production}
export DATABASE_URL=${DATABASE_URL:-sqlite:///notifications.db}
export REDIS_URL=${REDIS_URL:-redis://localhost:6379/0}

log "Environment: $FLASK_ENV"
log "Port: $PORT"
log "Database: ${DATABASE_URL%%@*}@***"  # Hide credentials in logs

# Wait for database to be ready (if using PostgreSQL)
if [[ $DATABASE_URL == postgresql* ]]; then
    log "Waiting for PostgreSQL to be ready..."
    
    # Extract host and port from DATABASE_URL
    DB_HOST=$(echo $DATABASE_URL | sed -n 's/.*@\([^:]*\):.*/\1/p')
    DB_PORT=$(echo $DATABASE_URL | sed -n 's/.*:\([0-9]*\)\/.*/\1/p')
    
    if [ ! -z "$DB_HOST" ] && [ ! -z "$DB_PORT" ]; then
        for i in {1..30}; do
            if nc -z $DB_HOST $DB_PORT; then
                log "PostgreSQL is ready!"
                break
            fi
            log "Waiting for PostgreSQL... ($i/30)"
            sleep 2
        done
    fi
fi

# Wait for Redis to be ready
if [[ $REDIS_URL == redis* ]]; then
    log "Waiting for Redis to be ready..."
    
    # Extract host and port from REDIS_URL
    REDIS_HOST=$(echo $REDIS_URL | sed -n 's/redis:\/\/\([^:]*\):.*/\1/p')
    REDIS_PORT=$(echo $REDIS_URL | sed -n 's/redis:\/\/[^:]*:\([0-9]*\).*/\1/p')
    
    if [ ! -z "$REDIS_HOST" ] && [ ! -z "$REDIS_PORT" ]; then
        for i in {1..30}; do
            if nc -z $REDIS_HOST $REDIS_PORT; then
                log "Redis is ready!"
                break
            fi
            log "Waiting for Redis... ($i/30)"
            sleep 2
        done
    fi
fi

# Initialize database if needed
log "Initializing database..."
python -c "
import os
os.environ.setdefault('FLASK_ENV', '$FLASK_ENV')
from app_new import create_app
from models import db

try:
    app = create_app('$FLASK_ENV')
    with app.app_context():
        # Create tables if they don't exist
        db.create_all()
        print('Database initialized successfully')
except Exception as e:
    print(f'Database initialization failed: {e}')
    exit(1)
"

# Run database migrations if in production
if [ "$FLASK_ENV" = "production" ]; then
    log "Running database migrations..."
    python -c "
import os
os.environ.setdefault('FLASK_ENV', 'production')
from flask_migrate import upgrade
from app_new import create_app

try:
    app = create_app('production')
    with app.app_context():
        upgrade()
        print('Database migrations completed')
except Exception as e:
    print(f'Database migrations failed: {e}')
    # Don't exit on migration failure in case it's the first deployment
"
fi

# Validate configuration
log "Validating configuration..."
python -c "
import os
os.environ.setdefault('FLASK_ENV', '$FLASK_ENV')
from app_new import create_app

try:
    app = create_app('$FLASK_ENV')
    with app.app_context():
        # Test database connection
        from models import db
        db.session.execute('SELECT 1')
        
        # Test Redis connection if configured
        if hasattr(app, 'redis_client'):
            app.redis_client.ping()
        
        print('Configuration validation passed')
except Exception as e:
    print(f'Configuration validation failed: {e}')
    exit(1)
"

log "Configuration validated successfully"

# Set up signal handlers for graceful shutdown
cleanup() {
    log "Received shutdown signal, cleaning up..."
    # Add any cleanup logic here
    exit 0
}

trap cleanup SIGTERM SIGINT

# Start the application
log "Starting application with command: $@"

# Replace the shell with the application process
exec "$@"
