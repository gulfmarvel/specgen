#!/usr/bin/env python3
"""
Fixed Paragraph Importer with Proper Schema and Monitoring
Uses composite keys to avoid duplicate paragraph ID issues
"""

import os
import sys
import json
import logging
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional
import time
from dataclasses import dataclass
import chardet
import re
import psycopg2

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ParagraphData:
    """Fixed paragraph data structure"""
    paragraph_number: int  # Sequential number within panel
    panel_paragraph_id: str  # e.g., "P0001"
    panel_id: str  # Panel identifier (not UUID)
    level: int
    order: int
    style_name: str
    content: str
    selected_by_default: bool = False

class FixedParagraphImporter:
    """Paragraph importer with fixed schema and proper monitoring"""
    
    def __init__(self):
        self.base_url = "http://localhost:8055"
        self.email = "admin@example.com"
        self.password = "password123"
        self.auth_token = None
        self.session = requests.Session()
        
        # Import configuration
        self.batch_size = 100
        self.max_retries = 3
        
        # Monitoring checkpoints
        self.monitoring_checkpoints = [10, 50, 100, 1000, 10000]
        self.current_checkpoint_index = 0
        
        # Stats
        self.stats = {
            'panels_processed': 0,
            'paragraphs_imported': 0,
            'paragraphs_failed': 0,
            'start_time': time.time(),
            'current_panel': '',
            'current_batch': 0
        }
        
        # Panel mapping
        self.panels_data = {}
        self.all_paragraphs = []
        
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
    
    def load_panel_mapping(self):
        """Load panel UUID mapping"""
        try:
            response = self.session.get(f"{self.base_url}/items/panels?fields=id,panel_id,name")
            if response.status_code == 200:
                panels = response.json()['data']
                for panel in panels:
                    self.panels_data[panel['panel_id']] = {
                        'uuid': panel['id'],
                        'name': panel['name']
                    }
                logger.info(f"✅ Loaded {len(self.panels_data)} panel mappings")
                return True
            return False
        except Exception as e:
            logger.error(f"❌ Error loading panels: {e}")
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
            
            # If no structured paragraphs found, extract from all text
            if not paragraphs:
                all_text = []
                for elem in root.iter():
                    if elem.text and elem.text.strip():
                        all_text.append(elem.text.strip())
                
                if all_text:
                    full_content = ' '.join(all_text)
                    sentences = re.split(r'[.!?]+', full_content)
                    
                    for i, sentence in enumerate(sentences):
                        sentence = sentence.strip()
                        if len(sentence) > 20:
                            panel_paragraph_id = f"P{i+1:04d}"
                            
                            paragraph = ParagraphData(
                                paragraph_number=i+1,
                                panel_paragraph_id=panel_paragraph_id,
                                panel_id=panel_id,
                                level=1,
                                order=i+1,
                                style_name="Normal",
                                content=sentence[:5000],
                                selected_by_default=False
                            )
                            paragraphs.append(paragraph)
            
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
            # Check via API
            response = self.session.get(f"{self.base_url}/items/paragraphs?aggregate[count]=*")
            if response.status_code == 200:
                api_count = response.json()['data'][0]['count']
                logger.info(f"   📊 API Count: {api_count}")
            else:
                api_count = -1
                logger.warning(f"   ⚠️ API Count failed: {response.status_code}")
            
            # Check via direct database
            conn = psycopg2.connect(
                host="localhost", port="5432", database="specgen",
                user="postgres", password="password123"
            )
            cur = conn.cursor()
            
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
            
            cur.close()
            conn.close()
            
            # Validation
            if api_count == db_count == expected_count and duplicate_count == 0:
                logger.info(f"   ✅ Checkpoint validation PASSED")
            else:
                logger.error(f"   ❌ Checkpoint validation FAILED")
                logger.error(f"      Expected: {expected_count}, API: {api_count}, DB: {db_count}")
                logger.error(f"      Duplicates: {duplicate_count}")
                
        except Exception as e:
            logger.error(f"   ❌ Checkpoint validation error: {e}")
    
    def import_paragraph_batch(self, batch_paragraphs: List[ParagraphData], batch_num: int) -> int:
        """Import a batch of paragraphs using new schema"""
        imported_count = 0
        
        for paragraph in batch_paragraphs:
            # Get panel UUID
            panel_info = self.panels_data.get(paragraph.panel_id)
            if not panel_info:
                logger.warning(f"⚠️ Panel {paragraph.panel_id} not found")
                continue
            
            paragraph_dict = {
                'paragraph_number': paragraph.paragraph_number,
                'panel_paragraph_id': paragraph.panel_paragraph_id,
                'panel_id': panel_info['uuid'],
                'level': paragraph.level,
                'order': paragraph.order,
                'style_name': paragraph.style_name,
                'content': paragraph.content,
                'selected_by_default': paragraph.selected_by_default,
                # Keep legacy field for compatibility but make it unique per panel
                'paragraph_id': f"{paragraph.panel_paragraph_id}_{paragraph.panel_id}"
            }
            
            # Import with retry
            for attempt in range(self.max_retries):
                try:
                    response = self.session.post(
                        f"{self.base_url}/items/paragraphs",
                        json=paragraph_dict,
                        timeout=30
                    )
                    
                    if response.status_code in [200, 201]:
                        imported_count += 1
                        break
                    elif response.status_code == 400:
                        logger.warning(f"⚠️ Validation error for {paragraph.panel_paragraph_id}: {response.text[:200]}")
                        break
                    else:
                        if attempt == self.max_retries - 1:
                            logger.warning(f"⚠️ Failed to import {paragraph.panel_paragraph_id}: {response.status_code}")
                            self.stats['paragraphs_failed'] += 1
                        
                except Exception as e:
                    if attempt == self.max_retries - 1:
                        logger.warning(f"⚠️ Error importing {paragraph.panel_paragraph_id}: {e}")
                        self.stats['paragraphs_failed'] += 1
                    time.sleep(0.1)
        
        return imported_count
    
    def import_all_paragraphs(self) -> bool:
        """Import all paragraphs with monitoring"""
        logger.info(f"🚀 STARTING FIXED PARAGRAPH IMPORT")
        logger.info("="*60)
        
        if not self.all_paragraphs:
            logger.error("❌ No paragraphs to import")
            return False
        
        total_batches = (len(self.all_paragraphs) + self.batch_size - 1) // self.batch_size
        logger.info(f"📊 Will process {total_batches} batches of {self.batch_size} paragraphs each")
        logger.info(f"📊 Monitoring checkpoints: {self.monitoring_checkpoints}")
        
        # Process in batches
        for batch_idx in range(0, len(self.all_paragraphs), self.batch_size):
            batch = self.all_paragraphs[batch_idx:batch_idx + self.batch_size]
            current_batch_num = (batch_idx // self.batch_size) + 1
            
            logger.info(f"\\n📦 Processing batch {current_batch_num}/{total_batches} ({len(batch)} paragraphs)")
            
            # Import batch
            imported_count = self.import_paragraph_batch(batch, current_batch_num)
            
            self.stats['current_batch'] = current_batch_num
            self.stats['paragraphs_imported'] += imported_count
            
            logger.info(f"   ✅ Batch {current_batch_num}: {imported_count}/{len(batch)} paragraphs imported")
            
            # Check monitoring checkpoints
            self.check_monitoring_checkpoint(self.stats['paragraphs_imported'])
            
            # Progress update every 50 batches
            if current_batch_num % 50 == 0:
                elapsed = time.time() - self.stats['start_time']
                rate = self.stats['paragraphs_imported'] / elapsed if elapsed > 0 else 0
                logger.info(f"   📈 Progress: {self.stats['paragraphs_imported']} total imported ({rate:.1f}/sec)")
            
            # Small delay between batches
            time.sleep(0.1)
        
        return True
    
    def generate_final_report(self):
        """Generate final import report"""
        elapsed = time.time() - self.stats['start_time']
        
        logger.info(f"\\n📊 FINAL IMPORT REPORT")
        logger.info("="*60)
        logger.info(f"⏱️ Duration: {elapsed:.1f} seconds")
        logger.info(f"📦 Panels processed: {self.stats['panels_processed']}")
        logger.info(f"📦 Batches processed: {self.stats['current_batch']}")
        logger.info(f"✅ Paragraphs imported: {self.stats['paragraphs_imported']}")
        logger.info(f"❌ Paragraphs failed: {self.stats['paragraphs_failed']}")
        
        if elapsed > 0:
            rate = self.stats['paragraphs_imported'] / elapsed
            logger.info(f"📈 Import rate: {rate:.1f} paragraphs/second")
        
        # Final validation
        try:
            response = self.session.get(f"{self.base_url}/items/paragraphs?aggregate[count]=*")
            if response.status_code == 200:
                final_count = response.json()['data'][0]['count']
                logger.info(f"🎯 Final count in database: {final_count:,}")
                
                if final_count == self.stats['paragraphs_imported']:
                    logger.info("✅ IMPORT COMPLETED SUCCESSFULLY")
                else:
                    logger.error(f"❌ Count mismatch: Expected {self.stats['paragraphs_imported']}, Got {final_count}")
            else:
                logger.error("❌ Could not verify final count")
        except Exception as e:
            logger.error(f"❌ Final validation error: {e}")

def main():
    """Execute fixed paragraph import"""
    logger.info("🔄 STARTING FIXED PARAGRAPH IMPORT WITH MONITORING")
    logger.info("="*70)
    
    importer = FixedParagraphImporter()
    
    # Step 1: Authenticate
    if not importer.authenticate():
        return 1
    
    # Step 2: Load panel mappings
    if not importer.load_panel_mapping():
        return 1
    
    # Step 3: Extract all paragraphs
    if not importer.extract_paragraphs_from_all_xmls():
        return 1
    
    # Step 4: Import with monitoring
    success = importer.import_all_paragraphs()
    
    # Step 5: Generate final report
    importer.generate_final_report()
    
    if success:
        logger.info("\\n✅ FIXED PARAGRAPH IMPORT COMPLETE")
        return 0
    else:
        logger.error("\\n❌ FIXED PARAGRAPH IMPORT FAILED")
        return 1

if __name__ == '__main__':
    exit(main())