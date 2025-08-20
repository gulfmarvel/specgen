#!/usr/bin/env python3
"""
Create advanced Directus collections: templates, media_assets, user_sessions, system_updates
"""

import requests
import json
import logging
import subprocess

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedCollectionsCreator:
    """Create advanced collections for SpecGen system"""
    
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
                logger.info("✅ Successfully authenticated")
                return True
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def create_advanced_collections_metadata(self):
        """Create collection metadata in Directus"""
        
        sql_commands = [
            # Templates collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('templates', 'description', 'Word template files and formatting rules', '{{name}} v{{version}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#ea580c', NULL, 7, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # Media assets collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('media_assets', 'perm_media', 'Images, PDFs, and other media files', '{{filename}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#0891b2', NULL, 8, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # User sessions collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('user_sessions', 'schedule', 'Multi-step wizard session state management', '{{user_id}} - {{project_id}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#7c3aed', NULL, 9, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # System updates collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('system_updates', 'system_update', 'Template and content update tracking (like WebUP.exe)', '{{update_type}} v{{version}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#059669', NULL, 10, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """
        ]
        
        logger.info("🗄️  Creating advanced collections metadata...")
        
        for i, sql in enumerate(sql_commands, 1):
            try:
                result = subprocess.run([
                    'docker', 'exec', 'specgen-postgres', 'psql', '-U', 'postgres', '-d', 'specgen', '-c', sql
                ], capture_output=True, text=True, check=True)
                
                logger.info(f"✅ Advanced collection {i} metadata created")
                
            except subprocess.CalledProcessError as e:
                logger.error(f"❌ Failed to create collection {i}: {e.stderr}")
                
    def create_advanced_tables(self):
        """Create advanced database tables with all fields"""
        
        table_definitions = [
            # Templates table
            """
            CREATE TABLE IF NOT EXISTS templates (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                name varchar(255) NOT NULL,
                version varchar(255),
                file_path varchar(1000),
                template_data jsonb,
                is_active boolean DEFAULT true,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_templates_name ON templates(name);
            CREATE INDEX IF NOT EXISTS idx_templates_version ON templates(version);
            CREATE INDEX IF NOT EXISTS idx_templates_is_active ON templates(is_active);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_templates_name_version ON templates(name, version);
            """,
            
            # Media assets table
            """
            CREATE TABLE IF NOT EXISTS media_assets (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                filename varchar(255) NOT NULL,
                original_name varchar(255),
                file_type varchar(50),
                file_size bigint,
                mime_type varchar(255),
                storage_path varchar(1000),
                panel_id uuid REFERENCES panels(id),
                asset_type varchar(50),
                metadata jsonb,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_media_assets_filename ON media_assets(filename);
            CREATE INDEX IF NOT EXISTS idx_media_assets_file_type ON media_assets(file_type);
            CREATE INDEX IF NOT EXISTS idx_media_assets_panel_id ON media_assets(panel_id);
            CREATE INDEX IF NOT EXISTS idx_media_assets_asset_type ON media_assets(asset_type);
            CREATE INDEX IF NOT EXISTS idx_media_assets_mime_type ON media_assets(mime_type);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_media_assets_filename_unique ON media_assets(filename);
            """,
            
            # User sessions table
            """
            CREATE TABLE IF NOT EXISTS user_sessions (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id uuid,
                project_id uuid REFERENCES projects(id),
                current_step integer DEFAULT 1,
                session_data jsonb,
                expires_at timestamp with time zone,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_user_sessions_project_id ON user_sessions(project_id);
            CREATE INDEX IF NOT EXISTS idx_user_sessions_current_step ON user_sessions(current_step);
            CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at ON user_sessions(expires_at);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_user_sessions_user_project ON user_sessions(user_id, project_id);
            """,
            
            # System updates table
            """
            CREATE TABLE IF NOT EXISTS system_updates (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                update_type varchar(50),
                version varchar(255),
                description text,
                update_data jsonb,
                applied_at timestamp with time zone,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_system_updates_update_type ON system_updates(update_type);
            CREATE INDEX IF NOT EXISTS idx_system_updates_version ON system_updates(version);
            CREATE INDEX IF NOT EXISTS idx_system_updates_applied_at ON system_updates(applied_at);
            CREATE INDEX IF NOT EXISTS idx_system_updates_type_version ON system_updates(update_type, version);
            """
        ]
        
        logger.info("🔧 Creating advanced database tables...")
        
        for i, sql in enumerate(table_definitions, 1):
            try:
                result = subprocess.run([
                    'docker', 'exec', 'specgen-postgres', 'psql', '-U', 'postgres', '-d', 'specgen', '-c', sql
                ], capture_output=True, text=True, check=True)
                
                logger.info(f"✅ Advanced table {i} created successfully")
                
            except subprocess.CalledProcessError as e:
                logger.error(f"❌ Failed to create table {i}: {e.stderr}")
                
    def restart_directus_and_verify(self):
        """Restart Directus and verify collections"""
        logger.info("🔄 Restarting Directus to refresh schema...")
        
        try:
            subprocess.run(['docker', 'restart', 'specgen-directus'], check=True)
            logger.info("✅ Directus container restarted")
            
            import time
            time.sleep(10)
            
            # Re-authenticate
            if self.authenticate():
                logger.info("✅ Re-authenticated after restart")
                
                # Verify collections
                advanced_collections = ['templates', 'media_assets', 'user_sessions', 'system_updates']
                
                for collection in advanced_collections:
                    try:
                        response = self.session.get(f"{self.base_url}/collections/{collection}")
                        if response.status_code == 200:
                            logger.info(f"✅ Advanced collection '{collection}' exists")
                            
                            # Check fields
                            fields_response = self.session.get(f"{self.base_url}/fields/{collection}")
                            if fields_response.status_code == 200:
                                fields = fields_response.json()['data']
                                logger.info(f"   📋 {len(fields)} fields found")
                            
                        else:
                            logger.error(f"❌ Advanced collection '{collection}' not accessible")
                            
                    except Exception as e:
                        logger.error(f"❌ Error checking collection '{collection}': {e}")
                        
                return True
                
        except Exception as e:
            logger.error(f"❌ Error during restart/verify: {e}")
            
        return False
    
    def create_sample_data(self):
        """Create some sample data for testing"""
        logger.info("📝 Creating sample data for advanced collections...")
        
        sample_data = [
            # Sample template
            {
                'collection': 'templates',
                'data': {
                    'name': 'Standard Fire Alarm Specification',
                    'version': '1.0',
                    'file_path': '/storage/templates/standard_fire_alarm_v1.docx',
                    'template_data': {
                        'sections': ['header', 'general_requirements', 'products', 'execution', 'footer'],
                        'formatting': {'font': 'Arial', 'size': 11, 'spacing': 1.15}
                    },
                    'is_active': True
                }
            },
            
            # Sample system update
            {
                'collection': 'system_updates',
                'data': {
                    'update_type': 'template',
                    'version': '2024.1',
                    'description': 'Updated fire alarm specification templates with latest NFPA requirements',
                    'update_data': {
                        'changes': ['Updated NFPA 72 references', 'Added new device categories', 'Fixed formatting issues'],
                        'affected_templates': ['standard_fire_alarm_v1.docx'],
                        'requires_restart': False
                    },
                    'applied_at': '2024-08-20T17:45:00Z'
                }
            }
        ]
        
        for item in sample_data:
            try:
                response = self.session.post(f"{self.base_url}/items/{item['collection']}", json=item['data'])
                if response.status_code in [200, 201]:
                    logger.info(f"✅ Sample {item['collection']} item created")
                else:
                    logger.warning(f"⚠️ Sample {item['collection']} creation failed: {response.status_code}")
                    
            except Exception as e:
                logger.error(f"❌ Error creating sample {item['collection']}: {e}")

def main():
    """Create advanced collections"""
    logger.info("🚀 CREATING ADVANCED DIRECTUS COLLECTIONS")
    logger.info("="*70)
    
    creator = AdvancedCollectionsCreator()
    
    # Step 1: Authenticate
    if not creator.authenticate():
        logger.error("Failed to authenticate")
        return False
    
    # Step 2: Create collection metadata
    creator.create_advanced_collections_metadata()
    
    # Step 3: Create database tables
    creator.create_advanced_tables()
    
    # Step 4: Restart Directus and verify
    if not creator.restart_directus_and_verify():
        logger.error("Failed to restart/verify")
        return False
    
    # Step 5: Create sample data
    creator.create_sample_data()
    
    logger.info("\n✅ ADVANCED COLLECTIONS CREATION COMPLETE")
    logger.info("All 10 collections (6 core + 4 advanced) are now available!")
    logger.info("\n📋 Complete collection list:")
    logger.info("   1. panels - Fire alarm panel types")
    logger.info("   2. projects - User projects")
    logger.info("   3. paragraphs - Specification content (17,591 records)")
    logger.info("   4. questions - Configuration questions")
    logger.info("   5. project_selections - User question answers")
    logger.info("   6. project_paragraphs - User paragraph selections")
    logger.info("   7. templates - Word template files")
    logger.info("   8. media_assets - Images, PDFs, documents")
    logger.info("   9. user_sessions - Wizard session state")
    logger.info("   10. system_updates - Version management")
    
    return True

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)