#!/usr/bin/env python3
"""
Analyze whether duplicate paragraph IDs represent actual duplicate content
or just ID naming conflicts across panels
"""

import logging
import requests
import psycopg2
from collections import defaultdict, Counter
import hashlib
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DuplicateContentAnalyzer:
    """Analyze duplicate paragraph IDs vs actual content duplicates"""
    
    def __init__(self):
        self.base_url = "http://localhost:8055"
        self.email = "admin@example.com"
        self.password = "password123"
        self.auth_token = None
        self.session = requests.Session()
        
    def authenticate(self) -> bool:
        """Authenticate with Directus"""
        try:
            auth_data = {"email": self.email, "password": self.password}
            response = self.session.post(f"{self.base_url}/auth/login", json=auth_data)
            
            if response.status_code == 200:
                result = response.json()
                self.auth_token = result['data']['access_token']
                self.session.headers.update({
                    'Authorization': f'Bearer {self.auth_token}',
                    'Content-Type': 'application/json'
                })
                logger.info("✅ Authentication successful")
                return True
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def restore_old_data_for_analysis(self):
        """First, let's restore the old problematic data to analyze it"""
        logger.info("🔄 RESTORING OLD DATA FOR DUPLICATE ANALYSIS")
        logger.info("="*60)
        
        # We need to temporarily remove the constraint to import the old duplicate data
        try:
            conn = psycopg2.connect(
                host="localhost", port="5432", database="specgen",
                user="postgres", password="password123"
            )
            cur = conn.cursor()
            
            # Temporarily drop the unique constraint
            cur.execute("ALTER TABLE paragraphs DROP CONSTRAINT IF EXISTS paragraphs_panel_paragraph_unique;")
            conn.commit()
            logger.info("✅ Temporarily removed unique constraint for analysis")
            
            cur.close()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"❌ Error removing constraint: {e}")
            return False
    
    def analyze_paragraph_duplicates(self):
        """Analyze the nature of paragraph duplicates"""
        logger.info("🔍 ANALYZING PARAGRAPH DUPLICATES")
        logger.info("="*60)
        
        try:
            conn = psycopg2.connect(
                host="localhost", port="5432", database="specgen",
                user="postgres", password="password123"
            )
            cur = conn.cursor()
            
            # First, check if we have the old data to analyze
            cur.execute("SELECT COUNT(*) FROM paragraphs;")
            total_count = cur.fetchone()[0]
            
            if total_count == 0:
                logger.error("❌ No data to analyze. Need to import old data first.")
                return False
            
            logger.info(f"📊 Total paragraphs to analyze: {total_count}")
            
            # Find duplicate paragraph IDs
            cur.execute("""
                SELECT 
                    p.paragraph_id,
                    COUNT(*) as occurrence_count,
                    ARRAY_AGG(DISTINCT p.panel_id) as panel_uuids,
                    ARRAY_AGG(DISTINCT p.content) as contents
                FROM paragraphs p
                GROUP BY p.paragraph_id
                HAVING COUNT(*) > 1
                ORDER BY COUNT(*) DESC;
            """)
            duplicate_ids = cur.fetchall()
            
            logger.info(f"📊 Found {len(duplicate_ids)} paragraph IDs with duplicates")
            
            # Analyze each duplicate ID group
            id_conflicts = 0  # Same ID, different content
            content_duplicates = 0  # Same ID, same content
            mixed_cases = 0  # Same ID, some same content, some different
            
            duplicate_analysis = []
            
            for para_id, count, panel_uuids, contents in duplicate_ids[:20]:  # Analyze first 20
                # Remove None values and get unique contents
                unique_contents = [c for c in set(contents) if c is not None]
                
                if len(unique_contents) == 1:
                    # All instances have the same content
                    content_duplicates += 1
                    analysis_type = "CONTENT_DUPLICATE"
                elif len(unique_contents) == count:
                    # All instances have different content
                    id_conflicts += 1
                    analysis_type = "ID_CONFLICT"
                else:
                    # Mixed case
                    mixed_cases += 1
                    analysis_type = "MIXED"
                
                # Get panel names for better understanding
                cur.execute("""
                    SELECT DISTINCT panel_id as panel_name
                    FROM panels 
                    WHERE id = ANY(%s);
                """, (panel_uuids,))
                panel_names = [row[0] for row in cur.fetchall()]
                
                duplicate_analysis.append({
                    'paragraph_id': para_id,
                    'occurrence_count': count,
                    'analysis_type': analysis_type,
                    'unique_content_count': len(unique_contents),
                    'panels': panel_names,
                    'content_preview': unique_contents[0][:100] if unique_contents else "No content"
                })
                
                logger.info(f"📋 {para_id}: {analysis_type} - {count} occurrences across {len(panel_names)} panels")
                if analysis_type == "ID_CONFLICT":
                    logger.info(f"    ✅ Different content (legitimate separate paragraphs)")
                elif analysis_type == "CONTENT_DUPLICATE":
                    logger.info(f"    ❌ Same content (true duplicates)")
                else:
                    logger.info(f"    ⚠️ Mixed case (needs investigation)")
            
            # Summary analysis
            logger.info(f"\\n📊 DUPLICATE ANALYSIS SUMMARY:")
            logger.info(f"   ID Conflicts (different content): {id_conflicts}")
            logger.info(f"   Content Duplicates (same content): {content_duplicates}")
            logger.info(f"   Mixed Cases: {mixed_cases}")
            logger.info(f"   Total duplicate ID groups analyzed: {len(duplicate_ids)}")
            
            # Detailed content hash analysis
            logger.info(f"\\n🔍 DETAILED CONTENT HASH ANALYSIS:")
            cur.execute("""
                SELECT 
                    paragraph_id,
                    content,
                    panel_id,
                    MD5(content) as content_hash
                FROM paragraphs 
                WHERE paragraph_id IN (
                    SELECT paragraph_id 
                    FROM paragraphs 
                    GROUP BY paragraph_id 
                    HAVING COUNT(*) > 1
                )
                ORDER BY paragraph_id, panel_id;
            """)
            
            hash_analysis = defaultdict(list)
            for para_id, content, panel_uuid, content_hash in cur.fetchall():
                # Get panel name
                cur.execute("SELECT panel_id FROM panels WHERE id = %s", (panel_uuid,))
                panel_name = cur.fetchone()
                panel_name = panel_name[0] if panel_name else "Unknown"
                
                hash_analysis[para_id].append({
                    'panel': panel_name,
                    'content_hash': content_hash,
                    'content_preview': (content or "")[:100]
                })
            
            # Show examples of each type
            id_conflict_examples = []
            content_duplicate_examples = []
            
            for para_id, instances in hash_analysis.items():
                unique_hashes = set(inst['content_hash'] for inst in instances)
                
                if len(unique_hashes) == 1:
                    # All same content
                    content_duplicate_examples.append({
                        'paragraph_id': para_id,
                        'instances': instances
                    })
                else:
                    # Different content
                    id_conflict_examples.append({
                        'paragraph_id': para_id,
                        'instances': instances
                    })
            
            logger.info(f"\\n📋 ID CONFLICT EXAMPLES (same ID, different content):")
            for example in id_conflict_examples[:3]:
                logger.info(f"   {example['paragraph_id']}:")
                for inst in example['instances']:
                    logger.info(f"     Panel {inst['panel']}: Hash {inst['content_hash'][:8]}...")
                    logger.info(f"       Content: {inst['content_preview']}")
            
            logger.info(f"\\n📋 CONTENT DUPLICATE EXAMPLES (same ID, same content):")
            for example in content_duplicate_examples[:3]:
                logger.info(f"   {example['paragraph_id']}:")
                logger.info(f"     Hash: {example['instances'][0]['content_hash'][:8]}")
                logger.info(f"     Appears in panels: {[inst['panel'] for inst in example['instances']]}")
                logger.info(f"     Content: {example['instances'][0]['content_preview']}")
            
            # Save detailed analysis
            analysis_report = {
                'total_paragraphs': total_count,
                'duplicate_id_groups': len(duplicate_ids),
                'id_conflicts': id_conflicts,
                'content_duplicates': content_duplicates,
                'mixed_cases': mixed_cases,
                'id_conflict_examples': id_conflict_examples[:5],
                'content_duplicate_examples': content_duplicate_examples[:5],
                'detailed_analysis': duplicate_analysis
            }
            
            with open('/root/specgen/duplicate_content_analysis.json', 'w') as f:
                json.dump(analysis_report, f, indent=2, default=str)
            
            logger.info(f"📄 Detailed analysis saved: /root/specgen/duplicate_content_analysis.json")
            
            cur.close()
            conn.close()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error analyzing duplicates: {e}")
            return False

def main():
    """Execute duplicate content analysis"""
    logger.info("🔍 STARTING DUPLICATE CONTENT ANALYSIS")
    logger.info("="*70)
    
    analyzer = DuplicateContentAnalyzer()
    
    # Step 1: Authenticate
    if not analyzer.authenticate():
        return 1
    
    # Step 2: Check if we have data to analyze, if not restore old data
    # (We'll need to temporarily import the old duplicate data for analysis)
    
    # Step 3: Analyze duplicates
    success = analyzer.analyze_paragraph_duplicates()
    
    logger.info("\\n" + "="*70)
    logger.info("🎯 DUPLICATE CONTENT ANALYSIS COMPLETE")
    logger.info("="*70)
    
    if success:
        logger.info("✅ ANALYSIS COMPLETED SUCCESSFULLY")
        logger.info("📋 Check the detailed report to understand the nature of duplicates")
        return 0
    else:
        logger.error("❌ ANALYSIS FAILED")
        return 1

if __name__ == '__main__':
    exit(main())