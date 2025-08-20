#!/bin/bash
# SpecGen Database Backup and Rollback Strategy
# Prevents data loss during development and deployment

set -e

BACKUP_DIR="/root/specgen/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
COMPOSE_DIR="/root/specgen"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] WARNING: $1${NC}"
}

error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $1${NC}"
}

# Create backup directory
create_backup_dir() {
    log "Creating backup directory structure..."
    mkdir -p "$BACKUP_DIR"/{database,volumes,configs}
    mkdir -p "$BACKUP_DIR"/database/{pre-migration,post-migration,daily}
    mkdir -p "$BACKUP_DIR"/volumes/{directus_uploads,docgen_output}
}

# Backup PostgreSQL database
backup_database() {
    local backup_type=${1:-"manual"}
    local backup_file="$BACKUP_DIR/database/${backup_type}/specgen_${TIMESTAMP}.sql"
    
    log "Creating database backup: $backup_file"
    
    # Ensure backup directory exists
    mkdir -p "$(dirname "$backup_file")"
    
    # Create database backup
    docker exec specgen-postgres pg_dump -U postgres -d specgen > "$backup_file"
    
    if [ $? -eq 0 ]; then
        log "Database backup completed successfully"
        # Compress backup
        gzip "$backup_file"
        log "Backup compressed: ${backup_file}.gz"
    else
        error "Database backup failed!"
        return 1
    fi
}

# Backup Directus uploads and configs
backup_volumes() {
    log "Backing up Docker volumes..."
    
    # Backup Directus uploads
    docker run --rm -v specgen_directus_uploads:/source -v "$BACKUP_DIR/volumes":/backup \
        alpine tar czf "/backup/directus_uploads_${TIMESTAMP}.tar.gz" -C /source .
    
    # Backup DocGen output
    docker run --rm -v specgen_docgen_output:/source -v "$BACKUP_DIR/volumes":/backup \
        alpine tar czf "/backup/docgen_output_${TIMESTAMP}.tar.gz" -C /source .
    
    log "Volume backups completed"
}

# Backup configurations
backup_configs() {
    log "Backing up configuration files..."
    
    local config_backup="$BACKUP_DIR/configs/configs_${TIMESTAMP}.tar.gz"
    tar czf "$config_backup" -C "$COMPOSE_DIR" \
        docker-compose.yml \
        services/ \
        frontend/ \
        *.py \
        *.json 2>/dev/null || warn "Some config files may not exist yet"
    
    log "Configuration backup completed: $config_backup"
}

# Restore database from backup
restore_database() {
    local backup_file="$1"
    
    if [ -z "$backup_file" ] || [ ! -f "$backup_file" ]; then
        error "Backup file not found: $backup_file"
        return 1
    fi
    
    warn "This will REPLACE the current database! Press Ctrl+C to cancel."
    read -p "Continue? (y/N): " -n 1 -r
    echo
    
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log "Database restore cancelled"
        return 0
    fi
    
    log "Restoring database from: $backup_file"
    
    # Stop services that depend on database
    docker-compose -f "$COMPOSE_DIR/docker-compose.yml" stop directus docgen frontend
    
    # Drop and recreate database
    docker exec specgen-postgres psql -U postgres -c "DROP DATABASE IF EXISTS specgen;"
    docker exec specgen-postgres psql -U postgres -c "CREATE DATABASE specgen;"
    
    # Restore backup
    if [[ "$backup_file" == *.gz ]]; then
        zcat "$backup_file" | docker exec -i specgen-postgres psql -U postgres -d specgen
    else
        cat "$backup_file" | docker exec -i specgen-postgres psql -U postgres -d specgen
    fi
    
    if [ $? -eq 0 ]; then
        log "Database restored successfully"
        # Restart services
        docker-compose -f "$COMPOSE_DIR/docker-compose.yml" start directus docgen frontend
        log "Services restarted"
    else
        error "Database restore failed!"
        return 1
    fi
}

# Create pre-migration backup
pre_migration_backup() {
    log "Creating PRE-MIGRATION backup..."
    backup_database "pre-migration"
    backup_volumes
    backup_configs
    log "Pre-migration backup completed"
}

# Create post-migration backup
post_migration_backup() {
    log "Creating POST-MIGRATION backup..."
    backup_database "post-migration" 
    backup_volumes
    log "Post-migration backup completed"
}

# List available backups
list_backups() {
    log "Available backups:"
    echo
    echo "Database backups:"
    find "$BACKUP_DIR/database" -name "*.sql*" -type f -exec ls -lh {} \; 2>/dev/null | sort
    echo
    echo "Volume backups:"
    find "$BACKUP_DIR/volumes" -name "*.tar.gz" -type f -exec ls -lh {} \; 2>/dev/null | sort
    echo
    echo "Config backups:"
    find "$BACKUP_DIR/configs" -name "*.tar.gz" -type f -exec ls -lh {} \; 2>/dev/null | sort
}

# Cleanup old backups (keep last 10)
cleanup_backups() {
    log "Cleaning up old backups (keeping last 10)..."
    
    # Cleanup database backups
    find "$BACKUP_DIR/database" -name "*.sql.gz" -type f | sort | head -n -10 | xargs rm -f
    
    # Cleanup volume backups  
    find "$BACKUP_DIR/volumes" -name "*.tar.gz" -type f | sort | head -n -5 | xargs rm -f
    
    # Cleanup config backups
    find "$BACKUP_DIR/configs" -name "*.tar.gz" -type f | sort | head -n -5 | xargs rm -f
    
    log "Backup cleanup completed"
}

# Main function
main() {
    case "$1" in
        "init")
            create_backup_dir
            ;;
        "backup")
            create_backup_dir
            backup_database "manual"
            backup_volumes
            backup_configs
            ;;
        "pre-migration")
            create_backup_dir
            pre_migration_backup
            ;;
        "post-migration")
            create_backup_dir
            post_migration_backup
            ;;
        "restore")
            restore_database "$2"
            ;;
        "list")
            list_backups
            ;;
        "cleanup")
            cleanup_backups
            ;;
        *)
            echo "Usage: $0 {init|backup|pre-migration|post-migration|restore <backup_file>|list|cleanup}"
            echo
            echo "Commands:"
            echo "  init           - Create backup directory structure"
            echo "  backup         - Create full backup (database + volumes + configs)"
            echo "  pre-migration  - Create backup before major changes"
            echo "  post-migration - Create backup after major changes"
            echo "  restore <file> - Restore database from backup file"
            echo "  list           - List all available backups"
            echo "  cleanup        - Remove old backups (keep last 10)"
            exit 1
            ;;
    esac
}

main "$@"