# Docker Deployment Guide

This guide explains how to run the Yu-Gi-Oh! API as a containerized application.

## Prerequisites

- Docker installed on your server
- Docker Compose installed (optional but recommended)

## Quick Start

### Using Docker Compose (Recommended)

1. **Build and start the container:**
   ```bash
   docker-compose up -d
   ```

2. **View logs:**
   ```bash
   docker-compose logs -f
   ```

3. **Stop the container:**
   ```bash
   docker-compose down
   ```

4. **Rebuild after code changes:**
   ```bash
   docker-compose up -d --build
   ```

### Using Docker Only

1. **Build the image:**
   ```bash
   docker build -t yugioh-api .
   ```

2. **Run the container:**
   ```bash
   docker run -d \
     --name yugioh-backend \
     -p 8000:8000 \
     -v $(pwd)/yugioh.db:/app/yugioh.db \
     -v $(pwd)/static/card_images:/app/static/card_images \
     --restart unless-stopped \
     yugioh-api
   ```

3. **View logs:**
   ```bash
   docker logs -f yugioh-backend
   ```

4. **Stop the container:**
   ```bash
   docker stop yugioh-backend
   docker rm yugioh-backend
   ```

## Accessing the API

Once running, the API will be available at:
- **API Base URL:** `http://localhost:8000`
- **API Docs:** `http://localhost:8000/docs`
- **Card Search:** `http://localhost:8000/cards/search?q=dark+magician`

If running on a server, replace `localhost` with your server's IP or domain.

## Running the Update Script in Docker

To update cards while the container is running:

```bash
docker exec -it yugioh-backend python update_cards.py
```

## Scheduled Updates with Cron (Linux Server)

Add this to your server's crontab to update cards daily at 3 AM:

```bash
# Run daily at 3:00 AM
0 3 * * * docker exec yugioh-backend python update_cards.py >> /var/log/yugioh-update.log 2>&1
```

## Directory Structure

```
lajinn-backend/
├── Dockerfile              # Docker image definition
├── docker-compose.yml      # Docker Compose configuration
├── .dockerignore          # Files to exclude from image
├── requirements.txt       # Python dependencies
├── main.py               # FastAPI application
├── db.py                 # Database configuration
├── models.py             # Database models
├── yugioh.db             # SQLite database (mounted as volume)
├── static/
│   └── card_images/      # Card images (mounted as volume)
├── routers/
│   └── cards.py          # API routes
└── utils/
    └── syntax_parser.py  # Search parser
```

## Configuration

### Environment Variables

You can add environment variables in `docker-compose.yml`:

```yaml
environment:
  - DATABASE_URL=sqlite+aiosqlite:///./yugioh.db
  - LOG_LEVEL=info
  - API_HOST=0.0.0.0
  - API_PORT=8000
```

### Port Configuration

To change the exposed port, edit `docker-compose.yml`:

```yaml
ports:
  - "3000:8000"  # Maps host port 3000 to container port 8000
```

### Volume Persistence

The database and card images are persisted using Docker volumes:
- `./yugioh.db:/app/yugioh.db` - Database file
- `./static/card_images:/app/static/card_images` - Card images

This ensures your data persists even if the container is removed.

## Reverse Proxy Setup (Nginx)

To expose the API through a domain with Nginx:

```nginx
server {
    listen 80;
    server_name yugioh-api.yourdomain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        proxy_pass http://localhost:8000/static/;
    }
}
```

## Troubleshooting

### Container won't start

Check logs:
```bash
docker-compose logs yugioh-api
```

### Permission errors with database

Ensure the database file has correct permissions:
```bash
chmod 644 yugioh.db
```

### Out of disk space

Remove old images and containers:
```bash
docker system prune -a
```

### Container keeps restarting

Check if port 8000 is already in use:
```bash
netstat -tulpn | grep 8000
```

## Performance Tuning

### Increase uvicorn workers

Edit the `CMD` in `Dockerfile`:
```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### Resource limits

Add resource limits in `docker-compose.yml`:
```yaml
services:
  yugioh-api:
    # ... other config ...
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 1G
        reservations:
          cpus: '1'
          memory: 512M
```

## Backup

### Backup database and images

```bash
# Create backup directory
mkdir -p backups

# Backup database
docker exec yugioh-backend sqlite3 /app/yugioh.db ".backup '/app/yugioh_backup.db'"
docker cp yugioh-backend:/app/yugioh_backup.db ./backups/yugioh_$(date +%Y%m%d).db

# Backup card images
tar -czf backups/card_images_$(date +%Y%m%d).tar.gz static/card_images/
```

### Restore from backup

```bash
# Stop container
docker-compose down

# Restore database
cp backups/yugioh_20231225.db yugioh.db

# Restore images
tar -xzf backups/card_images_20231225.tar.gz

# Start container
docker-compose up -d
```

## Security Notes

1. **Don't expose the database port** - The SQLite database is file-based and shouldn't be exposed
2. **Use environment variables** for sensitive data (if you add API keys later)
3. **Run behind a reverse proxy** with SSL/TLS for production
4. **Keep Docker images updated** - Rebuild periodically with latest base images

## Monitoring

### View real-time logs
```bash
docker-compose logs -f --tail=100
```

### Check container stats
```bash
docker stats yugioh-backend
```

### Health check
```bash
docker inspect --format='{{.State.Health.Status}}' yugioh-backend
```
