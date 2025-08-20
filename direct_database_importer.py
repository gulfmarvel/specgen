#!/usr/bin/env python3
"""
Direct Database Import with Proper Deduplication
Bypasses Directus API to ensure database triggers work correctly and prevent duplicates
"""

import os
import sys
import json
import logging
import psycopg2
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
import time
from dataclasses import dataclass
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ParagraphData:
    """Paragraph data structure for direct database insertion"""
    paragraph_number: int
    panel_paragraph_id: str  # e.g., "P0001"
    panel_id: str  # Panel identifier (not UUID)
    level: int
    order: int
    style_name: str
    content: str
    selected_by_default: bool = False

class DirectDatabaseImporter:
    """Direct database importer with deduplication and proper constraint handling"""
    
    def __init__(self):
        # Database connection
        self.db_params = {
            'host': 'localhost',
            'port': '5432',
            'database': 'specgen',
            'user': 'postgres',
            'password': 'password123'
        }
        
        # Import configuration
        self.batch_size = 100
        self.monitoring_checkpoints = [10, 50, 100, 1000, 5000, 10000]
        self.current_checkpoint_index = 0
        
        # Stats
        self.stats = {
            'panels_processed': 0,
            'paragraphs_imported': 0,
            'paragraphs_skipped': 0,
            'paragraphs_failed': 0,
            'start_time': time.time(),
            'current_panel': '',
            'current_batch': 0
        }
        
        # Panel mapping and deduplication
        self.panels_data = {}
        self.all_paragraphs = []
        self.existing_paragraphs: Set[tuple] = set()  # Track (panel_uuid, paragraph_number)
        
    def load_panel_mapping(self) -> bool:
        """Load panel UUID mapping from database"""
        try:
            conn = psycopg2.connect(**self.db_params)
            cur = conn.cursor()
            
            cur.execute("SELECT id, panel_id, name FROM panels;")
            panels = cur.fetchall()
            
            for panel_uuid, panel_id, name in panels:
                self.panels_data[panel_id] = {
                    'uuid': panel_uuid,
                    'name': name
                }
            
            cur.close()
            conn.close()
            
            logger.info(f"✅ Loaded {len(self.panels_data)} panel mappings")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error loading panels: {e}")
            return False
    
    def load_existing_paragraphs(self):
        """Load existing paragraphs to prevent duplicates"""
        try:
            conn = psycopg2.connect(**self.db_params)
            cur = conn.cursor()
            
            cur.execute("""
                SELECT panel_id, paragraph_number 
                FROM paragraphs 
                WHERE panel_id IS NOT NULL AND paragraph_number IS NOT NULL;
            """)
            existing = cur.fetchall()
            
            self.existing_paragraphs = set(existing)
            
            cur.close()
            conn.close()
            
            logger.info(f"✅ Loaded {len(self.existing_paragraphs)} existing paragraphs for deduplication")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error loading existing paragraphs: {e}")
            return False
    
    def extract_paragraphs_from_all_xmls(self):
        """Extract all paragraphs from XML files with proper numbering"""
        logger.info("📝 EXTRACTING PARAGRAPHS FROM ALL XML FILES")
        logger.info("="*60)
        
        locale_path = Path("/root/specificationGen/Locales/USA NFPA English DIV16")
        xml_files = [f for f in locale_path.glob("*.xml") if f.name not in ['Navigation.xml', 'SpecGen.xml']]
        
        all_paragraphs = []
        
        for xml_file in sorted(xml_files):
            logger.info(f"🔍 Processing: {xml_file.name}")
            panel_id = xml_file.stem
            
            if panel_id not in self.panels_data:
                logger.warning(f"⚠️ Panel {panel_id} not found in database, skipping")
                continue
            
            paragraphs = self.extract_paragraphs_from_xml(xml_file, panel_id)
            all_paragraphs.extend(paragraphs)
            logger.info(f"   📋 Extracted {len(paragraphs)} paragraphs")
            self.stats['panels_processed'] += 1
        
        logger.info(f"📊 Total paragraphs extracted: {len(all_paragraphs)}")
        self.all_paragraphs = all_paragraphs
        return len(all_paragraphs) > 0
    
    def extract_paragraphs_from_xml(self, xml_file: Path, panel_id: str) -> List[ParagraphData]:
        """Extract paragraphs from XML file with proper sequential numbering"""
        try:
            # Detect encoding
            with open(xml_file, 'rb') as f:
                raw_data = f.read(10240)
            
            encoding = 'utf-16le'
            if raw_data.startswith(b'\xff\xfe'):
                encoding = 'utf-16le'
            elif raw_data.startswith(b'\xfe\xff'):
                encoding = 'utf-16be'
            
            # Read and parse
            with open(xml_file, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read()
            
            # Clean and parse XML - extract just the Document part
            content = content.replace('\x00', '')
            
            # Find the actual Document element (skip DOCTYPE)
            doc_start = content.find('<Document')
            if doc_start == -1:
                raise Exception("No Document element found")
            
            doc_end = content.rfind('</Document>') + len('</Document>')
            if doc_end <= doc_start:
                raise Exception("No closing Document tag found")
            
            xml_content = content[doc_start:doc_end]
            root = ET.fromstring(xml_content)
            
            paragraphs = []
            paragraph_counter = 1  # Start from 1 for each panel
            
            # Focus on DocumentBody which contains the actual content
            doc_body = root.find('DocumentBody')
            if doc_body is not None:
                def extract_from_element(element, level=1, parent_order=0):
                    nonlocal paragraph_counter
                    order = parent_order
                    
                    # Extract text content
                    if element.text and element.text.strip():
                        text_content = element.text.strip()
                        if len(text_content) > 20:  # Only substantial content
                            panel_paragraph_id = f"P{paragraph_counter:04d}"
                            
                            paragraph = ParagraphData(
                                paragraph_number=paragraph_counter,
                                panel_paragraph_id=panel_paragraph_id,
                                panel_id=panel_id,
                                level=level,
                                order=order,
                                style_name=element.tag or "Normal",
                                content=text_content[:5000],  # Limit length
                                selected_by_default=False
                            )
                            paragraphs.append(paragraph)
                            paragraph_counter += 1
                            order += 1
                    
                    # Process children
                    for i, child in enumerate(element):
                        extract_from_element(child, level + 1, i)
                
                extract_from_element(doc_body)
            
            return paragraphs
            
        except Exception as e:
            logger.error(f"❌ Error processing {xml_file}: {e}")
            return []
    
    def check_monitoring_checkpoint(self, current_count: int):
        """Check if we've reached a monitoring checkpoint"""
        if (self.current_checkpoint_index < len(self.monitoring_checkpoints) and 
            current_count >= self.monitoring_checkpoints[self.current_checkpoint_index]):
            
            checkpoint = self.monitoring_checkpoints[self.current_checkpoint_index]
            logger.info(f"\\n🎯 MONITORING CHECKPOINT: {checkpoint} PARAGRAPHS")
            logger.info("="*60)
            
            # Detailed validation at checkpoint
            self.validate_import_at_checkpoint(current_count)
            
            self.current_checkpoint_index += 1
            
            # Pause for review at early checkpoints
            if checkpoint <= 100:
                logger.info(f"⏸️ Pausing for 2 seconds at checkpoint {checkpoint}...")
                time.sleep(2)
    
    def validate_import_at_checkpoint(self, expected_count: int):
        """Validate import integrity at monitoring checkpoint"""
        try:
            conn = psycopg2.connect(**self.db_params)
            cur = conn.cursor()
            
            # Check total count
            cur.execute("SELECT COUNT(*) FROM paragraphs;")
            db_count = cur.fetchone()[0]
            logger.info(f"   📊 DB Count: {db_count}")
            
            # Check for duplicates
            cur.execute("""
                SELECT COUNT(*) FROM (
                    SELECT panel_id, paragraph_number, COUNT(*)
                    FROM paragraphs
                    GROUP BY panel_id, paragraph_number
                    HAVING COUNT(*) > 1
                ) duplicates;
            """)
            duplicate_count = cur.fetchone()[0]
            logger.info(f"   📊 Duplicates: {duplicate_count}")
            
            # Check panel distribution
            cur.execute("""
                SELECT COUNT(DISTINCT panel_id) FROM paragraphs;
            """)
            panels_with_data = cur.fetchone()[0]
            logger.info(f"   📊 Panels with data: {panels_with_data}")
            
            # Check for NULL values in required fields
            cur.execute("""
                SELECT COUNT(*) FROM paragraphs 
                WHERE panel_id IS NULL OR paragraph_number IS NULL OR panel_paragraph_id IS NULL;
            """)
            null_count = cur.fetchone()[0]
            logger.info(f"   📊 Records with NULL required fields: {null_count}")
            
            cur.close()
            conn.close()
            
            # Validation
            if db_count == expected_count and duplicate_count == 0 and null_count == 0:
                logger.info(f"   ✅ Checkpoint validation PASSED")
            else:
                logger.error(f"   ❌ Checkpoint validation FAILED")
                logger.error(f"      Expected: {expected_count}, Got: {db_count}")
                logger.error(f"      Duplicates: {duplicate_count}, NULLs: {null_count}")
                
        except Exception as e:
            logger.error(f"   ❌ Checkpoint validation error: {e}")
    
    def import_paragraph_batch_direct(self, batch_paragraphs: List[ParagraphData], batch_num: int) -> int:
        """Import a batch of paragraphs directly to database"""
        imported_count = 0
        skipped_count = 0
        
        try:
            conn = psycopg2.connect(**self.db_params)
            cur = conn.cursor()
            
            for paragraph in batch_paragraphs:
                # Get panel UUID
                panel_info = self.panels_data.get(paragraph.panel_id)
                if not panel_info:
                    logger.warning(f"⚠️ Panel {paragraph.panel_id} not found")
                    continue
                
                panel_uuid = panel_info['uuid']
                
                # Check for existing paragraph (deduplication)
                if (panel_uuid, paragraph.paragraph_number) in self.existing_paragraphs:
                    skipped_count += 1
                    continue
                
                # Insert directly into database
                try:
                    cur.execute("""
                        INSERT INTO paragraphs (
                            paragraph_id,
                            panel_id,
                            paragraph_number,
                            panel_paragraph_id,
                            level,
                            "order",
                            style_name,
                            content,
                            selected_by_default
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """, (
                        f"{paragraph.panel_paragraph_id}_{paragraph.panel_id}",  # Legacy field
                        panel_uuid,
                        paragraph.paragraph_number,
                        paragraph.panel_paragraph_id,
                        paragraph.level,
                        paragraph.order,
                        paragraph.style_name,
                        paragraph.content,
                        paragraph.selected_by_default
                    ))
                    
                    # Add to existing set for future deduplication
                    self.existing_paragraphs.add((panel_uuid, paragraph.paragraph_number))
                    imported_count += 1
                    
                except psycopg2.IntegrityError as e:
                    if "duplicate key" in str(e).lower():
                        skipped_count += 1
                        cur.execute("ROLLBACK;")
                        cur.execute("BEGIN;")
                    else:
                        logger.error(f"❌ Integrity error for {paragraph.panel_paragraph_id}: {e}")
                        self.stats['paragraphs_failed'] += 1
                        cur.execute("ROLLBACK;")
                        cur.execute("BEGIN;")
                
                except Exception as e:
                    logger.error(f"❌ Error importing {paragraph.panel_paragraph_id}: {e}")
                    self.stats['paragraphs_failed'] += 1
                    cur.execute("ROLLBACK;")
                    cur.execute("BEGIN;")
            
            # Commit the batch
            conn.commit()
            
            cur.close()
            conn.close()
            
            if skipped_count > 0:
                logger.info(f"   ⏭️ Skipped {skipped_count} existing paragraphs")
            
            self.stats['paragraphs_skipped'] += skipped_count
            
        except Exception as e:
            logger.error(f"❌ Batch import error: {e}")
            return 0
        
        return imported_count
    
    def import_all_paragraphs_direct(self) -> bool:
        """Import all paragraphs directly to database with monitoring"""
        logger.info(f"🚀 STARTING DIRECT DATABASE IMPORT")
        logger.info("="*60)
        
        if not self.all_paragraphs:
            logger.error("❌ No paragraphs to import")
            return False
        
        total_batches = (len(self.all_paragraphs) + self.batch_size - 1) // self.batch_size
        logger.info(f"📊 Will process {total_batches} batches of {self.batch_size} paragraphs each")
        logger.info(f"📊 Monitoring checkpoints: {self.monitoring_checkpoints}")
        logger.info(f"📊 Starting with {len(self.existing_paragraphs)} existing paragraphs")
        
        # Process in batches
        for batch_idx in range(0, len(self.all_paragraphs), self.batch_size):
            batch = self.all_paragraphs[batch_idx:batch_idx + self.batch_size]
            current_batch_num = (batch_idx // self.batch_size) + 1
            
            logger.info(f"\\n📦 Processing batch {current_batch_num}/{total_batches} ({len(batch)} paragraphs)")
            
            # Import batch directly
            imported_count = self.import_paragraph_batch_direct(batch, current_batch_num)
            
            self.stats['current_batch'] = current_batch_num
            self.stats['paragraphs_imported'] += imported_count
            
            logger.info(f"   ✅ Batch {current_batch_num}: {imported_count}/{len(batch)} paragraphs imported")
            
            # Check monitoring checkpoints
            self.check_monitoring_checkpoint(self.stats['paragraphs_imported'])
            
            # Progress update every 25 batches
            if current_batch_num % 25 == 0:
                elapsed = time.time() - self.stats['start_time']
                rate = self.stats['paragraphs_imported'] / elapsed if elapsed > 0 else 0
                logger.info(f"   📈 Progress: {self.stats['paragraphs_imported']} imported, "
                          f"{self.stats['paragraphs_skipped']} skipped ({rate:.1f}/sec)")
            
            # Small delay between batches
            time.sleep(0.05)
        
        return True
    
    def generate_final_report(self):
        """Generate final import report"""
        elapsed = time.time() - self.stats['start_time']
        
        logger.info(f"\\n📊 FINAL DIRECT IMPORT REPORT")
        logger.info("="*60)
        logger.info(f"⏱️ Duration: {elapsed:.1f} seconds")
        logger.info(f"📦 Panels processed: {self.stats['panels_processed']}")
        logger.info(f"📦 Batches processed: {self.stats['current_batch']}")
        logger.info(f"✅ Paragraphs imported: {self.stats['paragraphs_imported']}")
        logger.info(f"⏭️ Paragraphs skipped (duplicates): {self.stats['paragraphs_skipped']}")
        logger.info(f"❌ Paragraphs failed: {self.stats['paragraphs_failed']}")
        
        if elapsed > 0:
            rate = self.stats['paragraphs_imported'] / elapsed
            logger.info(f"📈 Import rate: {rate:.1f} paragraphs/second")
        
        # Final validation
        try:
            conn = psycopg2.connect(**self.db_params)
            cur = conn.cursor()
            
            cur.execute("SELECT COUNT(*) FROM paragraphs;")
            final_count = cur.fetchone()[0]
            logger.info(f"🎯 Final count in database: {final_count:,}")
            
            # Check constraint violations
            cur.execute("""
                SELECT COUNT(*) FROM (
                    SELECT panel_id, paragraph_number, COUNT(*)
                    FROM paragraphs
                    GROUP BY panel_id, paragraph_number
                    HAVING COUNT(*) > 1
                ) duplicates;
            """)
            final_duplicates = cur.fetchone()[0]
            
            # Check all panels represented
            cur.execute("SELECT COUNT(DISTINCT panel_id) FROM paragraphs;")
            panels_with_data = cur.fetchone()[0]
            
            cur.close()
            conn.close()
            
            logger.info(f"🔍 Final validation:")
            logger.info(f"   Duplicates: {final_duplicates}")
            logger.info(f"   Panels with data: {panels_with_data}/19")
            
            if final_duplicates == 0:
                logger.info("✅ IMPORT COMPLETED SUCCESSFULLY - NO DUPLICATES")
            else:
                logger.error(f"❌ Import completed with {final_duplicates} duplicates")
                
        except Exception as e:
            logger.error(f"❌ Final validation error: {e}")

def main():
    """Execute direct database import"""
    logger.info("🔄 STARTING DIRECT DATABASE IMPORT WITH DEDUPLICATION")
    logger.info("="*70)
    
    importer = DirectDatabaseImporter()
    
    # Step 1: Load panel mappings
    if not importer.load_panel_mapping():
        return 1
    
    # Step 2: Load existing paragraphs for deduplication
    if not importer.load_existing_paragraphs():
        return 1
    
    # Step 3: Extract all paragraphs
    if not importer.extract_paragraphs_from_all_xmls():
        return 1
    
    # Step 4: Import directly with monitoring
    success = importer.import_all_paragraphs_direct()
    
    # Step 5: Generate final report
    importer.generate_final_report()
    
    if success:
        logger.info("\\n✅ DIRECT DATABASE IMPORT COMPLETE")
        return 0
    else:
        logger.error("\\n❌ DIRECT DATABASE IMPORT FAILED")
        return 1

if __name__ == '__main__':
    exit(main())