#!/usr/bin/env python3
"""
Fix Directus permissions for admin user to enable collection field creation
"""

import requests
import json
import logging
from typing import Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DirectusPermissionsFixer:
    """Fix Directus permissions for proper API access"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        
    def authenticate(self) -> bool:
        """Authenticate with Directus"""
        try:
            auth_data = {
                "email": self.email,
                "password": self.password
            }
            
            response = self.session.post(f"{self.base_url}/auth/login", json=auth_data)
            
            if response.status_code == 200:
                result = response.json()
                self.auth_token = result['data']['access_token']
                self.session.headers.update({
                    'Authorization': f'Bearer {self.auth_token}',
                    'Content-Type': 'application/json'
                })
                logger.info("✅ Successfully authenticated with Directus")
                return True
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error during authentication: {e}")
            return False
    
    def get_admin_role(self) -> str:
        """Get the admin role ID"""
        try:
            response = self.session.get(f"{self.base_url}/roles")
            if response.status_code == 200:
                roles = response.json()['data']
                for role in roles:
                    if role['admin_access']:
                        logger.info(f"Found admin role: {role['id']} - {role['name']}")
                        return role['id']
            return None
        except Exception as e:
            logger.error(f"Error getting admin role: {e}")
            return None
    
    def ensure_admin_permissions(self) -> bool:
        """Ensure admin has full permissions"""
        try:
            admin_role_id = self.get_admin_role()
            if not admin_role_id:
                logger.error("Could not find admin role")
                return False
            
            # Grant full permissions to admin role for system collections
            system_permissions = {
                "role": admin_role_id,
                "collection": "directus_fields",
                "action": "create",
                "permissions": {},
                "validation": {},
                "fields": "*"
            }
            
            response = self.session.post(f"{self.base_url}/permissions", json=system_permissions)
            if response.status_code in [200, 201]:
                logger.info("✅ Admin permissions for fields creation granted")
            elif response.status_code == 409:
                logger.info("⚠️  Admin permissions already exist")
            else:
                logger.warning(f"Permission grant response: {response.status_code}")
            
            # Also grant permissions for collections
            collections_permissions = {
                "role": admin_role_id,
                "collection": "directus_collections",
                "action": "create",
                "permissions": {},
                "validation": {},
                "fields": "*"
            }
            
            response = self.session.post(f"{self.base_url}/permissions", json=collections_permissions)
            if response.status_code in [200, 201]:
                logger.info("✅ Admin permissions for collections creation granted")
            
            return True
            
        except Exception as e:
            logger.error(f"Error ensuring admin permissions: {e}")
            return False
    
    def create_collections_with_schema(self) -> bool:
        """Create collections using Directus schema endpoint"""
        collections = [
            {
                "collection": "panels",
                "schema": {
                    "name": "panels",
                    "comment": "Fire alarm panel types and configurations"
                },
                "meta": {
                    "collection": "panels",
                    "icon": "memory",
                    "note": "Fire alarm panel types and configurations",
                    "display_template": "{{name}} ({{panel_id}})",
                    "color": "#2563eb"
                }
            },
            {
                "collection": "projects",
                "schema": {
                    "name": "projects",
                    "comment": "User projects with fire alarm specifications"
                },
                "meta": {
                    "collection": "projects",
                    "icon": "folder",
                    "note": "User projects with fire alarm specifications",
                    "display_template": "{{name}} - {{project_number}}",
                    "color": "#059669"
                }
            },
            {
                "collection": "paragraphs",
                "schema": {
                    "name": "paragraphs",
                    "comment": "Specification paragraph templates (17,591 records)"
                },
                "meta": {
                    "collection": "paragraphs",
                    "icon": "article",
                    "note": "Specification paragraph templates (17,591 records)",
                    "display_template": "{{paragraph_id}}: {{content}}",
                    "color": "#dc2626"
                }
            },
            {
                "collection": "questions",
                "schema": {
                    "name": "questions",
                    "comment": "Configuration questions for specification customization"
                },
                "meta": {
                    "collection": "questions",
                    "icon": "help",
                    "note": "Configuration questions for specification customization",
                    "display_template": "{{question_name}}",
                    "color": "#7c3aed"
                }
            },
            {
                "collection": "project_selections",
                "schema": {
                    "name": "project_selections",
                    "comment": "User selections for project questions"
                },
                "meta": {
                    "collection": "project_selections",
                    "icon": "check_circle",
                    "note": "User selections for project questions",
                    "display_template": "{{project_id.name}} - {{question_id.question_name}}",
                    "color": "#059669"
                }
            },
            {
                "collection": "project_paragraphs",
                "schema": {
                    "name": "project_paragraphs",
                    "comment": "User selections for project paragraphs"
                },
                "meta": {
                    "collection": "project_paragraphs",
                    "icon": "format_list_bulleted",
                    "note": "User selections for project paragraphs",
                    "display_template": "{{project_id.name}} - {{paragraph_id.paragraph_id}}",
                    "color": "#dc2626"
                }
            },
            {
                "collection": "templates",
                "schema": {
                    "name": "templates",
                    "comment": "Word template files and formatting rules"
                },
                "meta": {
                    "collection": "templates",
                    "icon": "description",
                    "note": "Word template files and formatting rules",
                    "display_template": "{{name}} v{{version}}",
                    "color": "#ea580c"
                }
            },
            {
                "collection": "media_assets",
                "schema": {
                    "name": "media_assets",
                    "comment": "Images, PDFs, and other media files"
                },
                "meta": {
                    "collection": "media_assets",
                    "icon": "perm_media",
                    "note": "Images, PDFs, and other media files",
                    "display_template": "{{filename}}",
                    "color": "#0891b2"
                }
            },
            {
                "collection": "user_sessions",
                "schema": {
                    "name": "user_sessions",
                    "comment": "Multi-step wizard session state management"
                },
                "meta": {
                    "collection": "user_sessions",
                    "icon": "schedule",
                    "note": "Multi-step wizard session state management",
                    "display_template": "{{user_created.first_name}} - {{project_id.name}}",
                    "color": "#7c3aed"
                }
            },
            {
                "collection": "system_updates",
                "schema": {
                    "name": "system_updates",
                    "comment": "Template and content update tracking"
                },
                "meta": {
                    "collection": "system_updates",
                    "icon": "system_update",
                    "note": "Template and content update tracking (like WebUP.exe)",
                    "display_template": "{{update_type}} v{{version}}",
                    "color": "#059669"
                }
            }
        ]
        
        for collection_data in collections:
            try:
                # First check if collection exists
                response = self.session.get(f"{self.base_url}/collections/{collection_data['collection']}")
                if response.status_code == 200:
                    logger.info(f"⚠️  Collection '{collection_data['collection']}' already exists")
                    continue
                
                # Create collection
                response = self.session.post(f"{self.base_url}/collections", json=collection_data)
                if response.status_code in [200, 201]:
                    logger.info(f"✅ Created collection: {collection_data['collection']}")
                else:
                    logger.error(f"Failed to create {collection_data['collection']}: {response.text}")
                    
            except Exception as e:
                logger.error(f"Error creating collection {collection_data['collection']}: {e}")
        
        return True

def main():
    """Main function to fix Directus permissions"""
    logger.info("🔧 FIXING DIRECTUS PERMISSIONS")
    logger.info("="*60)
    
    fixer = DirectusPermissionsFixer()
    
    # Authenticate
    if not fixer.authenticate():
        logger.error("Failed to authenticate")
        return False
    
    # Ensure admin permissions
    if not fixer.ensure_admin_permissions():
        logger.error("Failed to ensure admin permissions")
        return False
    
    # Create collections with proper schema
    if not fixer.create_collections_with_schema():
        logger.error("Failed to create collections")
        return False
    
    logger.info("\n✅ DIRECTUS PERMISSIONS FIXED")
    logger.info("Collections are ready for field configuration")
    logger.info("\n📋 Next steps:")
    logger.info("1. Run the field creation script")
    logger.info("2. Or manually add fields through Directus admin UI")
    
    return True

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)