# Bus Ticket AI - Deployment Guide

## Production Deployment

### 1. Server Requirements

**Minimum Requirements:**
- CPU: 2 cores
- RAM: 4GB
- Storage: 20GB SSD
- OS: Ubuntu 20.04+ / CentOS 8+

**Recommended Requirements:**
- CPU: 4 cores
- RAM: 8GB
- Storage: 50GB SSD
- OS: Ubuntu 22.04 LTS

### 2. Database Setup (PostgreSQL)

```bash
# Install PostgreSQL
sudo apt update
sudo apt install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
CREATE DATABASE bus_ticket_ai;
CREATE USER busticket WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE bus_ticket_ai TO busticket;
\q
```

### 3. Python Environment

```bash
# Install Python and pip
sudo apt install python3 python3-pip python3-venv

# Create project directory
sudo mkdir -p /opt/bus-ticket-ai
sudo chown $USER:$USER /opt/bus-ticket-ai
cd /opt/bus-ticket-ai

# Clone repository
git clone <your-repo-url> .

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install gunicorn psycopg2-binary
```

### 4. Environment Configuration

```bash
# Copy environment file
cp .env.example .env

# Edit environment variables
nano .env
```

**Production .env settings:**
```bash
DJANGO_SECRET_KEY=your-very-secure-secret-key
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
DATABASE_URL=postgresql://busticket:password@localhost:5432/bus_ticket_ai
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
```

### 5. Django Setup

```bash
# Run migrations
cd backend
python manage.py makemigrations
python manage.py migrate

# Collect static files
python manage.py collectstatic --noinput

# Create superuser
python manage.py createsuperuser

# Setup initial data
python ../setup_project.py
```

### 6. Gunicorn Configuration

Create `gunicorn.service`:
```bash
sudo nano /etc/systemd/system/gunicorn.service
```

```ini
[Unit]
Description=gunicorn daemon for Bus Ticket AI
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/bus-ticket-ai/backend
Environment="PATH=/opt/bus-ticket-ai/venv/bin"
ExecStart=/opt/bus-ticket-ai/venv/bin/gunicorn --workers 3 --bind unix:/opt/bus-ticket-ai/gunicorn.sock bus_ticket_ai.wsgi:application

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start gunicorn
sudo systemctl enable gunicorn
sudo systemctl start gunicorn
sudo systemctl status gunicorn
```

### 7. Nginx Configuration

```bash
# Install Nginx
sudo apt install nginx

# Create Nginx config
sudo nano /etc/nginx/sites-available/bus-ticket-ai
```

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    location = /favicon.ico { access_log off; log_not_found off; }
    
    location /static/ {
        root /opt/bus-ticket-ai/backend;
    }

    location /media/ {
        root /opt/bus-ticket-ai/backend;
    }

    location / {
        include proxy_params;
        proxy_pass http://unix:/opt/bus-ticket-ai/gunicorn.sock;
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/bus-ticket-ai /etc/nginx/sites-enabled
sudo nginx -t
sudo systemctl restart nginx
```

### 8. SSL Certificate (Let's Encrypt)

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Auto-renewal
sudo crontab -e
# Add: 0 12 * * * /usr/bin/certbot renew --quiet
```

### 9. Firewall Setup

```bash
# Configure UFW
sudo ufw allow 'Nginx Full'
sudo ufw allow ssh
sudo ufw enable
```

### 10. Monitoring and Logging

```bash
# Create log directory
sudo mkdir -p /var/log/bus-ticket-ai
sudo chown www-data:www-data /var/log/bus-ticket-ai

# Setup log rotation
sudo nano /etc/logrotate.d/bus-ticket-ai
```

```
/var/log/bus-ticket-ai/*.log {
    daily
    missingok
    rotate 52
    compress
    delaycompress
    notifempty
    create 644 www-data www-data
    postrotate
        systemctl reload gunicorn
    endscript
}
```

### 11. Backup Strategy

```bash
# Create backup script
sudo nano /opt/bus-ticket-ai/backup.sh
```

```bash
#!/bin/bash
BACKUP_DIR="/opt/backups/bus-ticket-ai"
DATE=$(date +%Y%m%d_%H%M%S)

# Create backup directory
mkdir -p $BACKUP_DIR

# Database backup
pg_dump -h localhost -U busticket bus_ticket_ai > $BACKUP_DIR/db_backup_$DATE.sql

# Media files backup
tar -czf $BACKUP_DIR/media_backup_$DATE.tar.gz /opt/bus-ticket-ai/backend/media/

# ML models backup
tar -czf $BACKUP_DIR/ml_models_backup_$DATE.tar.gz /opt/bus-ticket-ai/ml-models/

# Remove old backups (keep last 7 days)
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete
```

```bash
# Make backup script executable
sudo chmod +x /opt/bus-ticket-ai/backup.sh

# Schedule daily backups
sudo crontab -e
# Add: 0 2 * * * /opt/bus-ticket-ai/backup.sh
```

### 12. Performance Optimization

```bash
# Enable caching in Django settings
# Add to .env:
CACHE_URL=memcache://127.0.0.1:11211/

# Install and configure Redis
sudo apt install redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server
```

### 13. Health Checks

Create health check endpoint monitoring:
```bash
# Create monitoring script
sudo nano /opt/bus-ticket-ai/health_check.sh
```

```bash
#!/bin/bash
response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health/)
if [ $response != "200" ]; then
    echo "Health check failed with status $response"
    # Send alert or restart service
    sudo systemctl restart gunicorn
fi
```

### 14. Security Hardening

```bash
# Update system regularly
sudo apt update && sudo apt upgrade -y

# Configure fail2ban
sudo apt install fail2ban
sudo systemctl enable fail2ban
sudo systemctl start fail2ban

# Setup automatic security updates
sudo apt install unattended-upgrades
sudo dpkg-reconfigure unattended-upgrades
```

## Docker Deployment (Alternative)

### Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy application
COPY . .

# Collect static files
RUN python backend/manage.py collectstatic --noinput

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "backend.bus_ticket_ai.wsgi:application"]
```

### docker-compose.yml
```yaml
version: '3.8'

services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: bus_ticket_ai
      POSTGRES_USER: busticket
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  web:
    build: .
    command: gunicorn --bind 0.0.0.0:8000 backend.bus_ticket_ai.wsgi:application
    volumes:
      - static_volume:/app/backend/staticfiles
      - media_volume:/app/backend/media
    ports:
      - "8000:8000"
    depends_on:
      - db
    environment:
      - DATABASE_URL=postgresql://busticket:password@db:5432/bus_ticket_ai

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - static_volume:/app/backend/staticfiles
      - media_volume:/app/backend/media
    depends_on:
      - web

volumes:
  postgres_data:
  static_volume:
  media_volume:
```

## Troubleshooting

### Common Issues

**1. Gunicorn won't start**
```bash
# Check logs
sudo journalctl -u gunicorn

# Check permissions
sudo chown -R www-data:www-data /opt/bus-ticket-ai
```

**2. Database connection errors**
```bash
# Check PostgreSQL status
sudo systemctl status postgresql

# Test connection
psql -h localhost -U busticket -d bus_ticket_ai
```

**3. Static files not loading**
```bash
# Check Nginx configuration
sudo nginx -t

# Restart Nginx
sudo systemctl restart nginx
```

**4. SSL certificate issues**
```bash
# Check certificate status
sudo certbot certificates

# Renew certificate
sudo certbot renew
```

## Monitoring Tools

### Recommended Tools
- **New Relic** - Application performance monitoring
- **Sentry** - Error tracking
- **Grafana** - Metrics visualization
- **Prometheus** - Metrics collection

### Basic Monitoring Setup
```bash
# Install monitoring tools
sudo apt install htop iotop nethogs

# Monitor system resources
htop
iotop
nethogs
```

## Scaling Considerations

### Horizontal Scaling
- Load balancer configuration
- Multiple app servers
- Database read replicas
- CDN for static assets

### Vertical Scaling
- Increase server resources
- Optimize database queries
- Implement caching strategies
- Use Redis for session storage

---

**For production support, consider using managed services like:**
- **Database**: AWS RDS, Google Cloud SQL
- **Cache**: Redis Labs, AWS ElastiCache
- **Monitoring**: Datadog, New Relic
- **CDN**: CloudFlare, AWS CloudFront
