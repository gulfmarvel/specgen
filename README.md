# SpecGen V3 - Modern Fire Alarm Specification Generator

## Overview
SpecGen V3 is a modern web-based replacement for the legacy VB6 fire alarm specification generator. It provides a comprehensive system for generating fire alarm specifications with 17,488+ paragraphs imported from legacy XML data.

## Architecture
- **Frontend**: Modern HTML/CSS/JavaScript web interface
- **Backend**: Directus CMS with PostgreSQL database  
- **Document Generation**: Python-based Word document generation
- **Containerization**: Docker Compose for easy deployment

## Features
- ✅ **Multi-step Configuration Wizard**: 5-step process for system configuration
- ✅ **Panel Selection**: 19 available fire alarm control panels
- ✅ **Feature Configuration**: Audio systems, amplifiers, supervision options
- ✅ **Detection Devices**: Comprehensive addressable and conventional options (29+ types)
- ✅ **Notification Appliances**: Horns, strobes, speakers, combination devices
- ✅ **Interface Integration**: BMS, elevator, HVAC, security system interfaces
- ✅ **Smart Document Generation**: Feature-based paragraph filtering
- ✅ **Professional Output**: Microsoft Word format specifications

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Python 3.8+

### Deployment
```bash
# Clone the repository
git clone https://github.com/gulfmarvel/specgen.git
cd specgen

# Start all services
docker-compose up -d

# Access the applications
# Web Interface: http://localhost:3002
# Configuration Wizard: http://localhost:3002/wizard.html
# Admin Panel: http://localhost:8055 (admin@example.com / password123)
```

### Services
| Service | Port | Description |
|---------|------|-------------|
| Web Interface | 3002 | Main user interface |
| Directus CMS | 8055 | Admin panel & API |
| PostgreSQL | 5432 | Database |
| Document Service | 5000 | Document generation API |

## Database
- **17,488 paragraphs** imported from legacy XML
- **19 fire alarm panels** with complete specifications
- **Comprehensive device library** with all addressable types
- **Paragraph filtering** based on feature selections

## Version Control
This repository uses Git for version control to track all changes and maintain code history.

## License
Proprietary - Gulf Marvel Systems