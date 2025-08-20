#!/usr/bin/env python3
"""
Simple Import Validator - Check database consistency and import gaps
Focuses on what's actually in the database rather than re-parsing XML
"""

import logging
import requests
import psycopg2
from collections import defaultdict, Counter
import json
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleImportValidator:
    """Simple validator focusing on database consistency"""
    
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
    
    def check_database_integrity(self):
        """Check database for gaps, duplicates, and inconsistencies"""
        logger.info("🔍 CHECKING DATABASE INTEGRITY")
        logger.info("="*60)
        
        try:
            # Connect directly to PostgreSQL
            conn = psycopg2.connect(
                host="localhost",
                port="5432", 
                database="specgen",
                user="postgres",
                password="password123"
            )
            cur = conn.cursor()
            
            # 1. Check for duplicate paragraph_ids
            logger.info("🔍 Checking for duplicate paragraph IDs...")
            cur.execute("""
                SELECT paragraph_id, COUNT(*) as count
                FROM paragraphs
                GROUP BY paragraph_id
                HAVING COUNT(*) > 1
                ORDER BY count DESC;
            """)
            duplicates = cur.fetchall()
            
            if duplicates:
                logger.error(f"❌ Found {len(duplicates)} duplicate paragraph IDs:")
                for para_id, count in duplicates[:10]:  # Show first 10
                    logger.error(f"   {para_id}: {count} copies")
            else:
                logger.info("✅ No duplicate paragraph IDs found")
            
            # 2. Check paragraph ID pattern consistency
            logger.info("🔍 Checking paragraph ID patterns...")
            cur.execute("""
                SELECT 
                    paragraph_id,
                    panel_id,
                    SUBSTRING(paragraph_id FROM '^P([0-9]+)_') as paragraph_number,
                    SUBSTRING(paragraph_id FROM '_(.+)$') as panel_suffix
                FROM paragraphs
                WHERE paragraph_id ~ '^P[0-9]+_'
                ORDER BY paragraph_id;
            """)
            paragraphs = cur.fetchall()
            
            # Analyze paragraph numbering by panel
            panel_ranges = defaultdict(list)
            panel_names = {}
            
            for para_id, panel_uuid, para_num, panel_suffix in paragraphs:
                if para_num:
                    # Get panel name
                    if panel_uuid not in panel_names:
                        cur.execute("SELECT panel_id, name FROM panels WHERE id = %s", (panel_uuid,))
                        panel_info = cur.fetchone()
                        if panel_info:
                            panel_names[panel_uuid] = panel_info[1]
                    
                    panel_ranges[panel_suffix].append(int(para_num))
            
            # Check for gaps in numbering
            logger.info("🔍 Checking for gaps in paragraph numbering...")
            total_gaps = 0
            for panel_suffix, numbers in panel_ranges.items():
                numbers.sort()
                panel_name = panel_names.get(next((k for k in panel_names.keys() if k.endswith(panel_suffix)), None), panel_suffix)
                
                gaps = []
                for i in range(1, len(numbers)):
                    if numbers[i] - numbers[i-1] > 1:
                        gap_start = numbers[i-1] + 1
                        gap_end = numbers[i] - 1
                        gaps.append((gap_start, gap_end))
                
                if gaps:
                    logger.warning(f"⚠️ Panel {panel_name}: {len(gaps)} gaps in numbering")
                    total_gaps += len(gaps)
                    for gap_start, gap_end in gaps[:5]:  # Show first 5 gaps
                        if gap_start == gap_end:
                            logger.warning(f"   Missing: P{gap_start:04d}_{panel_suffix}")
                        else:
                            logger.warning(f"   Missing: P{gap_start:04d} to P{gap_end:04d}_{panel_suffix}")
                else:
                    logger.info(f"✅ Panel {panel_name}: No gaps (P{numbers[0]:04d} to P{numbers[-1]:04d})")
            
            if total_gaps == 0:
                logger.info("✅ No gaps in paragraph numbering found")
            
            # 3. Check import timeline
            logger.info("🔍 Checking import timeline...")
            cur.execute("""
                SELECT 
                    DATE_TRUNC('minute', date_created) as import_minute,
                    COUNT(*) as paragraphs_imported
                FROM paragraphs
                GROUP BY DATE_TRUNC('minute', date_created)
                ORDER BY import_minute;
            """)
            timeline = cur.fetchall()
            
            logger.info(f"📊 Import timeline ({len(timeline)} time periods):")
            for import_time, count in timeline[-10:]:  # Show last 10 periods
                logger.info(f"   {import_time}: {count} paragraphs")
            
            # Check for import interruptions (gaps in timeline)
            timeline_gaps = []
            for i in range(1, len(timeline)):
                prev_time = timeline[i-1][0]
                curr_time = timeline[i][0]
                time_diff = (curr_time - prev_time).total_seconds() / 60  # minutes
                
                if time_diff > 10:  # More than 10 minutes gap
                    timeline_gaps.append((prev_time, curr_time, time_diff))
            
            if timeline_gaps:
                logger.warning(f"⚠️ Found {len(timeline_gaps)} import interruptions:")
                for prev_time, curr_time, gap_minutes in timeline_gaps:
                    logger.warning(f"   {prev_time} to {curr_time} ({gap_minutes:.1f} min gap)")
            else:
                logger.info("✅ No significant import interruptions found")
            
            # 4. Check panel distribution
            logger.info("🔍 Checking panel distribution...")
            cur.execute("""
                SELECT 
                    p.name as panel_name,
                    p.panel_id,
                    COUNT(para.id) as paragraph_count,
                    MIN(para.date_created) as first_import,
                    MAX(para.date_created) as last_import
                FROM panels p
                LEFT JOIN paragraphs para ON p.id = para.panel_id
                GROUP BY p.id, p.name, p.panel_id
                ORDER BY paragraph_count DESC;
            """)
            panel_stats = cur.fetchall()
            
            logger.info(f"📊 Panel distribution:")
            total_paragraphs = 0
            for panel_name, panel_id, count, first_import, last_import in panel_stats:
                total_paragraphs += count
                logger.info(f"   {panel_name}: {count} paragraphs")
                if count > 0:
                    logger.info(f"      First: {first_import}, Last: {last_import}")
            
            logger.info(f"📊 Total paragraphs across all panels: {total_paragraphs}")
            
            # 5. Overall summary
            logger.info("\\n📋 VALIDATION SUMMARY:")
            logger.info(f"   Total paragraphs: {total_paragraphs:,}")
            logger.info(f"   Duplicate IDs: {len(duplicates)}")
            logger.info(f"   Numbering gaps: {total_gaps}")
            logger.info(f"   Import interruptions: {len(timeline_gaps)}")
            logger.info(f"   Panels with data: {sum(1 for _, _, count, _, _ in panel_stats if count > 0)}/19")
            
            # Determine overall status
            issues_found = len(duplicates) + total_gaps + len(timeline_gaps)
            
            if issues_found == 0:
                logger.info("✅ DATABASE INTEGRITY: GOOD")
                integrity_status = "GOOD"
            else:
                logger.warning(f"⚠️ DATABASE INTEGRITY: {issues_found} ISSUES FOUND")
                integrity_status = "ISSUES_FOUND"
            
            # Save report
            report = {
                'timestamp': datetime.now().isoformat(),
                'total_paragraphs': total_paragraphs,
                'duplicate_ids': len(duplicates),
                'numbering_gaps': total_gaps,
                'import_interruptions': len(timeline_gaps),
                'panels_with_data': sum(1 for _, _, count, _, _ in panel_stats if count > 0),
                'integrity_status': integrity_status,
                'panel_distribution': [
                    {
                        'panel_name': name,
                        'panel_id': pid,
                        'paragraph_count': count,
                        'first_import': str(first) if first else None,
                        'last_import': str(last) if last else None
                    }
                    for name, pid, count, first, last in panel_stats
                ],
                'duplicate_details': duplicates,
                'timeline_gaps': [
                    {
                        'prev_time': str(prev),
                        'curr_time': str(curr), 
                        'gap_minutes': gap
                    }
                    for prev, curr, gap in timeline_gaps
                ]
            }
            
            with open('/root/specgen/import_validation_report.json', 'w') as f:
                json.dump(report, f, indent=2, default=str)
            
            logger.info("📄 Detailed report saved: /root/specgen/import_validation_report.json")
            
            cur.close()
            conn.close()
            
            return integrity_status == "GOOD"
            
        except Exception as e:
            logger.error(f"❌ Database integrity check error: {e}")
            return False

def main():
    """Execute simple import validation"""
    logger.info("🔍 STARTING SIMPLE IMPORT VALIDATION")
    logger.info("="*70)
    
    validator = SimpleImportValidator()
    
    # Step 1: Authenticate
    if not validator.authenticate():
        return 1
    
    # Step 2: Check database integrity
    is_valid = validator.check_database_integrity()
    
    logger.info("\\n" + "="*70)
    logger.info("🎯 SIMPLE IMPORT VALIDATION COMPLETE")
    logger.info("="*70)
    
    if is_valid:
        logger.info("✅ DATABASE INTEGRITY VALIDATED")
        return 0
    else:
        logger.error("❌ DATABASE INTEGRITY ISSUES DETECTED")
        return 1

if __name__ == '__main__':
    exit(main())