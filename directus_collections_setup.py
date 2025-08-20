#!/usr/bin/env python3
"""
Directus Collections Setup for SpecGen
Creates all 10 enhanced collections with proper schema, relationships, and indexes
"""

import requests
import json
import time
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DirectusCollectionManager:
    """Manages Directus collections creation and configuration"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        
    def authenticate(self) -> bool:
        """Authenticate with Directus and get access token"""
        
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
                logger.error(f"❌ Authentication failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error during authentication: {e}")
            return False
    
    def wait_for_directus(self, max_attempts: int = 30) -> bool:
        """Wait for Directus to be ready"""
        
        logger.info("⏳ Waiting for Directus to be ready...")
        
        for attempt in range(max_attempts):
            try:
                response = requests.get(f"{self.base_url}/server/health", timeout=5)
                if response.status_code == 200:
                    logger.info("✅ Directus is ready")
                    return True
            except Exception:
                pass
            
            logger.info(f"   Attempt {attempt + 1}/{max_attempts} - waiting 5 seconds...")
            time.sleep(5)
        
        logger.error("❌ Directus failed to start within timeout")
        return False
    
    def collection_exists(self, collection_name: str) -> bool:
        """Check if collection already exists"""
        
        try:
            response = self.session.get(f"{self.base_url}/collections/{collection_name}")
            return response.status_code == 200
        except Exception:
            return False
    
    def create_collection(self, collection_data: Dict[str, Any]) -> bool:
        """Create a collection with fields"""
        
        collection_name = collection_data['collection']
        
        try:
            if self.collection_exists(collection_name):
                logger.info(f"⚠️  Collection '{collection_name}' already exists, skipping...")
                return True
            
            response = self.session.post(f"{self.base_url}/collections", json=collection_data)
            
            if response.status_code in [200, 201]:
                logger.info(f"✅ Created collection: {collection_name}")
                return True
            else:
                logger.error(f"❌ Failed to create collection {collection_name}: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error creating collection {collection_name}: {e}")
            return False
    
    def create_field(self, collection_name: str, field_data: Dict[str, Any]) -> bool:
        """Create a field in a collection"""
        
        try:
            response = self.session.post(f"{self.base_url}/fields/{collection_name}", json=field_data)
            
            if response.status_code in [200, 201]:
                return True
            else:
                logger.error(f"❌ Failed to create field in {collection_name}: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error creating field in {collection_name}: {e}")
            return False
    
    def get_collection_schemas(self) -> List[Dict[str, Any]]:
        """Get all collection schemas based on our analysis"""
        
        return [
            # 1. PANELS - Fire alarm panel types
            {
                "collection": "panels",
                "meta": {
                    "collection": "panels",
                    "note": "Fire alarm panel types and configurations",
                    "display_template": "{{name}} ({{panel_id}})",
                    "icon": "memory",
                    "color": "#2563eb"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "panel_id",
                        "type": "string",
                        "meta": {"required": True, "note": "Unique panel identifier from SpecGen"},
                        "schema": {"is_unique": True, "is_indexed": True}
                    },
                    {
                        "field": "name",
                        "type": "string",
                        "meta": {"required": True, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "filename",
                        "type": "string",
                        "meta": {"width": "half", "note": "Original template filename"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "description",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "picture",
                        "type": "string",
                        "meta": {"interface": "file-image", "note": "Panel image file"},
                        "schema": {}
                    },
                    {
                        "field": "capacity",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "when_to_choose",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "datasheet_url",
                        "type": "string",
                        "meta": {"interface": "input-url", "width": "half"},
                        "schema": {}
                    },
                    {
                        "field": "version",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    }
                ]
            },
            
            # 2. PROJECTS - User projects
            {
                "collection": "projects", 
                "meta": {
                    "collection": "projects",
                    "note": "User projects with fire alarm specifications",
                    "display_template": "{{name}} - {{project_number}}",
                    "icon": "folder",
                    "color": "#059669"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "name",
                        "type": "string",
                        "meta": {"required": True, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "project_number", 
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "project_date",
                        "type": "date",
                        "meta": {"interface": "datetime", "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "engineer",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "contact",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {}
                    },
                    {
                        "field": "phone",
                        "type": "string",
                        "meta": {"width": "half", "interface": "input-mask", "options": {"mask": "(###) ###-####"}},
                        "schema": {}
                    },
                    {
                        "field": "email",
                        "type": "string",
                        "meta": {"interface": "input-email", "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "address1",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {}
                    },
                    {
                        "field": "address2",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {}
                    },
                    {
                        "field": "city",
                        "type": "string",
                        "meta": {"width": "third"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "state",
                        "type": "string",
                        "meta": {"width": "third"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "zip",
                        "type": "string",
                        "meta": {"width": "third"},
                        "schema": {}
                    },
                    {
                        "field": "country",
                        "type": "string",
                        "meta": {"width": "half", "options": {"choices": [{"text": "United States", "value": "US"}, {"text": "Canada", "value": "CA"}]}},
                        "schema": {"is_indexed": True, "default_value": "US"}
                    },
                    {
                        "field": "spec_title",
                        "type": "string",
                        "meta": {"width": "full"},
                        "schema": {}
                    },
                    {
                        "field": "header",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "footer",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "selected_panel",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}},
                        "schema": {"foreign_key_table": "panels", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "status",
                        "type": "string",
                        "meta": {"interface": "select-dropdown", "options": {"choices": [{"text": "Draft", "value": "draft"}, {"text": "In Progress", "value": "in_progress"}, {"text": "Completed", "value": "completed"}]}, "width": "half"},
                        "schema": {"is_indexed": True, "default_value": "draft"}
                    },
                    {
                        "field": "user_created",
                        "type": "uuid",
                        "meta": {"special": ["user-created"], "interface": "select-dropdown-m2o", "options": {"template": "{{first_name}} {{last_name}}"}, "display": "user", "readonly": True, "hidden": True, "width": "half"},
                        "schema": {"foreign_key_table": "directus_users", "foreign_key_column": "id", "is_indexed": True}
                    }
                ]
            },
            
            # 3. PARAGRAPHS - Specification content (17,591 records)
            {
                "collection": "paragraphs",
                "meta": {
                    "collection": "paragraphs",
                    "note": "Specification paragraph templates (17,591 records)",
                    "display_template": "{{paragraph_id}}: {{content}}",
                    "icon": "article",
                    "color": "#dc2626"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "paragraph_id",
                        "type": "string",
                        "meta": {"required": True, "width": "half", "note": "P1, P2, P3, etc."},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "panel_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "panels", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "level",
                        "type": "integer",
                        "meta": {"interface": "input", "width": "third", "note": "Hierarchy level (1-6)"},
                        "schema": {"is_indexed": True, "default_value": 1}
                    },
                    {
                        "field": "order",
                        "type": "integer",
                        "meta": {"interface": "input", "width": "third", "note": "Order within level"},
                        "schema": {"is_indexed": True, "default_value": 1}
                    },
                    {
                        "field": "style_name",
                        "type": "string",
                        "meta": {"width": "third"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "content",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html", "note": "Full paragraph content"},
                        "schema": {}
                    },
                    {
                        "field": "selected_by_default",
                        "type": "boolean",
                        "meta": {"interface": "boolean", "width": "half"},
                        "schema": {"is_indexed": True, "default_value": False}
                    },
                    {
                        "field": "is_edited",
                        "type": "boolean", 
                        "meta": {"interface": "boolean", "width": "half"},
                        "schema": {"default_value": False}
                    }
                ]
            },
            
            # 4. QUESTIONS - Configuration questions
            {
                "collection": "questions",
                "meta": {
                    "collection": "questions",
                    "note": "Configuration questions for specification customization",
                    "display_template": "{{question_name}}",
                    "icon": "help",
                    "color": "#7c3aed"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "question_id",
                        "type": "string",
                        "meta": {"required": True, "width": "half", "note": "Q1, Q2, Q3, etc."},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "panel_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "panels", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "question_name",
                        "type": "string",
                        "meta": {"required": True, "width": "full"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "description",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "picture",
                        "type": "string",
                        "meta": {"interface": "file-image"},
                        "schema": {}
                    },
                    {
                        "field": "when_to_choose",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "datasheet_url",
                        "type": "string",
                        "meta": {"interface": "input-url"},
                        "schema": {}
                    },
                    {
                        "field": "related_paragraphs",
                        "type": "text",
                        "meta": {"note": "Comma-separated paragraph IDs"},
                        "schema": {}
                    },
                    {
                        "field": "selected_by_default",
                        "type": "boolean",
                        "meta": {"interface": "boolean"},
                        "schema": {"is_indexed": True, "default_value": False}
                    }
                ]
            },
            
            # 5. PROJECT_SELECTIONS - User question answers
            {
                "collection": "project_selections",
                "meta": {
                    "collection": "project_selections",
                    "note": "User selections for project questions",
                    "display_template": "{{project_id.name}} - {{question_id.question_name}}",
                    "icon": "check_circle",
                    "color": "#059669"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "project_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "projects", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "question_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{question_name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "questions", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "selected",
                        "type": "boolean",
                        "meta": {"interface": "boolean"},
                        "schema": {"is_indexed": True, "default_value": False}
                    }
                ]
            },
            
            # 6. PROJECT_PARAGRAPHS - User paragraph selections
            {
                "collection": "project_paragraphs",
                "meta": {
                    "collection": "project_paragraphs",
                    "note": "User selections for project paragraphs",
                    "display_template": "{{project_id.name}} - {{paragraph_id.paragraph_id}}",
                    "icon": "format_list_bulleted",
                    "color": "#dc2626"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "project_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "projects", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "paragraph_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{paragraph_id}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "paragraphs", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "selected",
                        "type": "boolean",
                        "meta": {"interface": "boolean", "width": "half"},
                        "schema": {"is_indexed": True, "default_value": False}
                    },
                    {
                        "field": "custom_content",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html", "note": "User customized content"},
                        "schema": {}
                    }
                ]
            }
        ]
    
    def get_advanced_collection_schemas(self) -> List[Dict[str, Any]]:
        """Get advanced collection schemas"""
        
        return [
            # 7. TEMPLATES - Word template management
            {
                "collection": "templates",
                "meta": {
                    "collection": "templates",
                    "note": "Word template files and formatting rules",
                    "display_template": "{{name}} v{{version}}",
                    "icon": "description",
                    "color": "#ea580c"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "name",
                        "type": "string",
                        "meta": {"required": True, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "version",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "file_path",
                        "type": "string",
                        "meta": {"interface": "input-file", "note": "Path to template file"},
                        "schema": {}
                    },
                    {
                        "field": "template_data",
                        "type": "json",
                        "meta": {"interface": "input-code", "options": {"language": "json"}},
                        "schema": {}
                    },
                    {
                        "field": "is_active",
                        "type": "boolean",
                        "meta": {"interface": "boolean"},
                        "schema": {"is_indexed": True, "default_value": True}
                    }
                ]
            },
            
            # 8. MEDIA_ASSETS - Image and document management
            {
                "collection": "media_assets",
                "meta": {
                    "collection": "media_assets", 
                    "note": "Images, PDFs, and other media files",
                    "display_template": "{{filename}}",
                    "icon": "perm_media",
                    "color": "#0891b2"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "filename",
                        "type": "string",
                        "meta": {"required": True, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "original_name",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {}
                    },
                    {
                        "field": "file_type",
                        "type": "string",
                        "meta": {"interface": "select-dropdown", "options": {"choices": [{"text": "Image", "value": "image"}, {"text": "PDF", "value": "pdf"}, {"text": "Document", "value": "document"}]}, "width": "third"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "file_size",
                        "type": "integer",
                        "meta": {"width": "third", "display": "filesize"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "mime_type",
                        "type": "string",
                        "meta": {"width": "third"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "storage_path",
                        "type": "string",
                        "meta": {"note": "Full path to stored file"},
                        "schema": {}
                    },
                    {
                        "field": "panel_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "panels", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "asset_type",
                        "type": "string",
                        "meta": {"interface": "select-dropdown", "options": {"choices": [{"text": "Panel Image", "value": "panel_image"}, {"text": "Product Photo", "value": "product_photo"}, {"text": "Datasheet", "value": "datasheet"}, {"text": "Diagram", "value": "diagram"}]}, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "metadata",
                        "type": "json",
                        "meta": {"interface": "input-code", "options": {"language": "json"}},
                        "schema": {}
                    }
                ]
            },
            
            # 9. USER_SESSIONS - Wizard session state
            {
                "collection": "user_sessions",
                "meta": {
                    "collection": "user_sessions",
                    "note": "Multi-step wizard session state management",
                    "display_template": "{{user_created.first_name}} - {{project_id.name}}",
                    "icon": "schedule",
                    "color": "#7c3aed"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "user_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "user", "width": "half"},
                        "schema": {"foreign_key_table": "directus_users", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "project_id",
                        "type": "uuid",
                        "meta": {"interface": "select-dropdown-m2o", "display": "related-values", "display_options": {"template": "{{name}}"}, "width": "half"},
                        "schema": {"foreign_key_table": "projects", "foreign_key_column": "id", "is_indexed": True}
                    },
                    {
                        "field": "current_step",
                        "type": "integer",
                        "meta": {"interface": "input", "note": "Current wizard step (1-8)"},
                        "schema": {"is_indexed": True, "default_value": 1}
                    },
                    {
                        "field": "session_data",
                        "type": "json",
                        "meta": {"interface": "input-code", "options": {"language": "json"}},
                        "schema": {}
                    },
                    {
                        "field": "expires_at",
                        "type": "timestamp",
                        "meta": {"interface": "datetime"},
                        "schema": {"is_indexed": True}
                    }
                ]
            },
            
            # 10. SYSTEM_UPDATES - Version management
            {
                "collection": "system_updates",
                "meta": {
                    "collection": "system_updates",
                    "note": "Template and content update tracking (like WebUP.exe)",
                    "display_template": "{{update_type}} v{{version}}",
                    "icon": "system_update",
                    "color": "#059669"
                },
                "fields": [
                    {
                        "field": "id",
                        "type": "uuid",
                        "meta": {"hidden": True, "readonly": True},
                        "schema": {"is_primary_key": True}
                    },
                    {
                        "field": "update_type",
                        "type": "string",
                        "meta": {"interface": "select-dropdown", "options": {"choices": [{"text": "Template", "value": "template"}, {"text": "Panel", "value": "panel"}, {"text": "Content", "value": "content"}, {"text": "System", "value": "system"}]}, "width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "version",
                        "type": "string",
                        "meta": {"width": "half"},
                        "schema": {"is_indexed": True}
                    },
                    {
                        "field": "description",
                        "type": "text",
                        "meta": {"interface": "input-rich-text-html"},
                        "schema": {}
                    },
                    {
                        "field": "update_data",
                        "type": "json",
                        "meta": {"interface": "input-code", "options": {"language": "json"}},
                        "schema": {}
                    },
                    {
                        "field": "applied_at",
                        "type": "timestamp",
                        "meta": {"interface": "datetime"},
                        "schema": {"is_indexed": True}
                    }
                ]
            }
        ]
    
    def setup_all_collections(self) -> Dict[str, bool]:
        """Create all collections and fields"""
        
        results = {}
        
        # Get all collection schemas
        core_collections = self.get_collection_schemas()
        advanced_collections = self.get_advanced_collection_schemas()
        all_collections = core_collections + advanced_collections
        
        logger.info(f"🏗️  Creating {len(all_collections)} collections...")
        
        for collection_data in all_collections:
            collection_name = collection_data['collection']
            logger.info(f"\n📋 Creating collection: {collection_name}")
            
            # Create collection first
            collection_def = {
                "collection": collection_name,
                "meta": collection_data['meta']
            }
            
            success = self.create_collection(collection_def)
            if not success:
                results[collection_name] = False
                continue
            
            # Create fields
            field_success = True
            for field_data in collection_data['fields']:
                if not self.create_field(collection_name, field_data):
                    field_success = False
                    
            results[collection_name] = field_success
            
            if field_success:
                logger.info(f"   ✅ {collection_name}: {len(collection_data['fields'])} fields created")
            else:
                logger.error(f"   ❌ {collection_name}: Some fields failed to create")
        
        return results
    
def main():
    """Main setup function"""
    logger.info("🚀 STARTING DIRECTUS COLLECTIONS SETUP")
    logger.info("="*60)
    
    # Create collection manager
    manager = DirectusCollectionManager()
    
    # Wait for Directus to be ready
    if not manager.wait_for_directus():
        logger.error("❌ Failed to connect to Directus")
        return False
    
    # Authenticate
    if not manager.authenticate():
        logger.error("❌ Failed to authenticate with Directus") 
        return False
    
    # Create all collections
    results = manager.setup_all_collections()
    
    # Summary
    successful = sum(1 for success in results.values() if success)
    total = len(results)
    
    logger.info(f"\n📊 COLLECTIONS SETUP SUMMARY:")
    logger.info(f"   ✅ Successful: {successful}/{total}")
    
    if successful < total:
        logger.info("   ❌ Failed collections:")
        for collection_name, success in results.items():
            if not success:
                logger.info(f"      - {collection_name}")
    
    logger.info(f"\n🎯 ENHANCED COLLECTIONS CREATED:")
    logger.info("   1. panels - Fire alarm panel types (19 records)")
    logger.info("   2. projects - User projects with specifications")
    logger.info("   3. paragraphs - Specification content (17,591 records)")
    logger.info("   4. questions - Configuration questions")
    logger.info("   5. project_selections - User question answers")
    logger.info("   6. project_paragraphs - User paragraph selections")
    logger.info("   7. templates - Word template management")
    logger.info("   8. media_assets - Images, PDFs, documents")
    logger.info("   9. user_sessions - Wizard session state")
    logger.info("   10. system_updates - Version management")
    
    return successful == total

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)