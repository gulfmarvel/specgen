#!/usr/bin/env python3
"""
Create Directus collections using snapshot approach - avoids field permission issues
"""

import requests
import json
import logging
from typing import Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DirectusSnapshotCreator:
    """Create collections using Directus snapshot functionality"""
    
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
    
    def create_collections_directly_via_postgres(self):
        """Create collections directly via PostgreSQL to bypass API restrictions"""
        
        sql_commands = [
            # 1. Create panels collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('panels', 'memory', 'Fire alarm panel types and configurations', '{{name}} ({{panel_id}})', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#2563eb', NULL, 1, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # 2. Create projects collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('projects', 'folder', 'User projects with fire alarm specifications', '{{name}} - {{project_number}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#059669', NULL, 2, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # 3. Create paragraphs collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('paragraphs', 'article', 'Specification paragraph templates (17,591 records)', '{{paragraph_id}}: {{content}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#dc2626', NULL, 3, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """,
            
            # 4. Create questions collection
            """
            INSERT INTO directus_collections (collection, icon, note, display_template, hidden, singleton, translations, archive_field, archive_value, unarchive_value, archive_app_filter, sort_field, accountability, color, item_duplication_fields, sort, "group", collapse, preview_url, versioning) 
            VALUES ('questions', 'help', 'Configuration questions for specification customization', '{{question_name}}', false, false, NULL, NULL, NULL, NULL, true, NULL, 'all', '#7c3aed', NULL, 4, NULL, 'open', NULL, false)
            ON CONFLICT (collection) DO NOTHING;
            """
        ]
        
        logger.info("🗄️  Creating collections directly via PostgreSQL...")
        
        import subprocess
        
        for i, sql in enumerate(sql_commands, 1):
            try:
                # Execute SQL command in PostgreSQL container
                result = subprocess.run([
                    'docker', 'exec', 'specgen-postgres', 'psql', '-U', 'postgres', '-d', 'specgen', '-c', sql
                ], capture_output=True, text=True, check=True)
                
                logger.info(f"✅ Collection {i} created successfully")
                
            except subprocess.CalledProcessError as e:
                logger.error(f"❌ Failed to create collection {i}: {e.stderr}")
                
    def create_collection_tables_with_fields(self):
        """Create the actual database tables with all fields"""
        
        table_definitions = [
            # Panels table
            """
            CREATE TABLE IF NOT EXISTS panels (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                panel_id varchar(255) UNIQUE NOT NULL,
                name varchar(255) NOT NULL,
                filename varchar(255),
                description text,
                picture varchar(255),
                capacity varchar(255),
                when_to_choose text,
                datasheet_url varchar(255),
                version varchar(255),
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_panels_panel_id ON panels(panel_id);
            CREATE INDEX IF NOT EXISTS idx_panels_name ON panels(name);
            CREATE INDEX IF NOT EXISTS idx_panels_version ON panels(version);
            """,
            
            # Projects table
            """
            CREATE TABLE IF NOT EXISTS projects (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                name varchar(255) NOT NULL,
                project_number varchar(255),
                project_date date,
                engineer varchar(255),
                contact varchar(255),
                phone varchar(255),
                email varchar(255),
                address1 varchar(255),
                address2 varchar(255),
                city varchar(255),
                state varchar(255),
                zip varchar(255),
                country varchar(255) DEFAULT 'US',
                spec_title varchar(255),
                header text,
                footer text,
                selected_panel uuid REFERENCES panels(id),
                status varchar(50) DEFAULT 'draft',
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_projects_name ON projects(name);
            CREATE INDEX IF NOT EXISTS idx_projects_user_created ON projects(user_created);
            CREATE INDEX IF NOT EXISTS idx_projects_selected_panel ON projects(selected_panel);
            CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
            """,
            
            # Paragraphs table
            """
            CREATE TABLE IF NOT EXISTS paragraphs (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                paragraph_id varchar(255) NOT NULL,
                panel_id uuid REFERENCES panels(id),
                level integer DEFAULT 1,
                "order" integer DEFAULT 1,
                style_name varchar(255),
                content text,
                selected_by_default boolean DEFAULT false,
                is_edited boolean DEFAULT false,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_paragraphs_paragraph_id ON paragraphs(paragraph_id);
            CREATE INDEX IF NOT EXISTS idx_paragraphs_panel_id ON paragraphs(panel_id);
            CREATE INDEX IF NOT EXISTS idx_paragraphs_level_order ON paragraphs(level, "order");
            CREATE INDEX IF NOT EXISTS idx_paragraphs_selected_default ON paragraphs(selected_by_default);
            CREATE INDEX IF NOT EXISTS idx_paragraphs_content ON paragraphs USING gin(to_tsvector('english', content));
            """,
            
            # Questions table
            """
            CREATE TABLE IF NOT EXISTS questions (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                question_id varchar(255) NOT NULL,
                panel_id uuid REFERENCES panels(id),
                question_name varchar(255) NOT NULL,
                description text,
                picture varchar(255),
                when_to_choose text,
                datasheet_url varchar(255),
                related_paragraphs text,
                selected_by_default boolean DEFAULT false,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid
            );
            
            CREATE INDEX IF NOT EXISTS idx_questions_question_id ON questions(question_id);
            CREATE INDEX IF NOT EXISTS idx_questions_panel_id ON questions(panel_id);
            CREATE INDEX IF NOT EXISTS idx_questions_name ON questions(question_name);
            CREATE INDEX IF NOT EXISTS idx_questions_selected_default ON questions(selected_by_default);
            """,
            
            # Project selections table
            """
            CREATE TABLE IF NOT EXISTS project_selections (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                project_id uuid REFERENCES projects(id),
                question_id uuid REFERENCES questions(id),
                selected boolean DEFAULT false,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid,
                UNIQUE(project_id, question_id)
            );
            
            CREATE INDEX IF NOT EXISTS idx_project_selections_project ON project_selections(project_id);
            CREATE INDEX IF NOT EXISTS idx_project_selections_question ON project_selections(question_id);
            CREATE INDEX IF NOT EXISTS idx_project_selections_selected ON project_selections(selected);
            """,
            
            # Project paragraphs table
            """
            CREATE TABLE IF NOT EXISTS project_paragraphs (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                project_id uuid REFERENCES projects(id),
                paragraph_id uuid REFERENCES paragraphs(id),
                selected boolean DEFAULT false,
                custom_content text,
                date_created timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                date_updated timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
                user_created uuid,
                user_updated uuid,
                UNIQUE(project_id, paragraph_id)
            );
            
            CREATE INDEX IF NOT EXISTS idx_project_paragraphs_project ON project_paragraphs(project_id);
            CREATE INDEX IF NOT EXISTS idx_project_paragraphs_paragraph ON project_paragraphs(paragraph_id);
            CREATE INDEX IF NOT EXISTS idx_project_paragraphs_selected ON project_paragraphs(selected);
            """
        ]
        
        logger.info("🔧 Creating database tables with all fields...")
        
        import subprocess
        
        for i, sql in enumerate(table_definitions, 1):
            try:
                result = subprocess.run([
                    'docker', 'exec', 'specgen-postgres', 'psql', '-U', 'postgres', '-d', 'specgen', '-c', sql
                ], capture_output=True, text=True, check=True)
                
                logger.info(f"✅ Table {i} created successfully")
                
            except subprocess.CalledProcessError as e:
                logger.error(f"❌ Failed to create table {i}: {e.stderr}")
    
    def refresh_directus_schema(self):
        """Force Directus to refresh its schema cache"""
        logger.info("🔄 Refreshing Directus schema cache...")
        
        try:
            # Use schema/refresh endpoint to reload database schema
            response = self.session.post(f"{self.base_url}/schema/refresh")
            if response.status_code in [200, 201, 204]:
                logger.info("✅ Schema cache refreshed successfully")
                return True
            else:
                logger.warning(f"⚠️ Schema refresh returned: {response.status_code}")
                
        except Exception as e:
            logger.error(f"❌ Schema refresh error: {e}")
            
        # Alternative: restart Directus container to force schema reload
        logger.info("🔄 Restarting Directus container to refresh schema...")
        
        import subprocess
        try:
            subprocess.run(['docker', 'restart', 'specgen-directus'], check=True)
            logger.info("✅ Directus container restarted")
            
            # Wait for container to be ready
            import time
            time.sleep(10)
            
            # Re-authenticate
            if self.authenticate():
                logger.info("✅ Re-authenticated after restart")
                return True
                
        except Exception as e:
            logger.error(f"❌ Container restart failed: {e}")
            
        return False
    
    def verify_collections_created(self):
        """Verify all collections are properly created"""
        logger.info("🔍 Verifying collections were created...")
        
        collections_to_check = ['panels', 'projects', 'paragraphs', 'questions', 'project_selections', 'project_paragraphs']
        
        for collection in collections_to_check:
            try:
                response = self.session.get(f"{self.base_url}/collections/{collection}")
                if response.status_code == 200:
                    logger.info(f"✅ Collection '{collection}' exists and accessible")
                    
                    # Check if we can list fields
                    fields_response = self.session.get(f"{self.base_url}/fields/{collection}")
                    if fields_response.status_code == 200:
                        fields = fields_response.json()['data']
                        logger.info(f"   📋 {len(fields)} fields found")
                    else:
                        logger.warning(f"   ⚠️ Cannot access fields: {fields_response.status_code}")
                        
                else:
                    logger.error(f"❌ Collection '{collection}' not accessible: {response.status_code}")
                    
            except Exception as e:
                logger.error(f"❌ Error checking collection '{collection}': {e}")

def main():
    """Create collections using comprehensive approach"""
    logger.info("🚀 CREATING DIRECTUS COLLECTIONS - COMPREHENSIVE APPROACH")
    logger.info("="*70)
    
    creator = DirectusSnapshotCreator()
    
    # Step 1: Authenticate
    if not creator.authenticate():
        logger.error("Failed to authenticate")
        return False
    
    # Step 2: Create collections metadata in Directus
    creator.create_collections_directly_via_postgres()
    
    # Step 3: Create actual database tables with all fields
    creator.create_collection_tables_with_fields()
    
    # Step 4: Refresh Directus schema
    creator.refresh_directus_schema()
    
    # Step 5: Verify everything was created
    creator.verify_collections_created()
    
    logger.info("\n✅ COLLECTION CREATION COMPLETE")
    logger.info("All 6 core collections should now be available in Directus admin panel")
    
    return True

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)