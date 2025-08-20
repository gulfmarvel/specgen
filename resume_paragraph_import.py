#!/usr/bin/env python3
"""
Resume Paragraph Import from Batch 57
Continue importing remaining paragraphs (5,600+ to ~19,500)
"""

import os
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ParagraphData:
    """Structured paragraph data"""
    paragraph_id: str
    panel_id: str
    level: int
    order: int
    style_name: str
    content: str
    selected_by_default: bool = False

class ParagraphImportResume:
    """Resume paragraph import from where it left off"""
    
    def __init__(self):
        self.base_url = "http://localhost:8055"
        self.email = "admin@example.com" 
        self.password = "password123"
        self.auth_token = None
        self.session = requests.Session()
        
        # Import configuration
        self.batch_size = 100
        self.start_batch = 107  # Resume from batch 107 (current: 10,600 paragraphs)
        self.max_retries = 3
        
        # Stats
        self.stats = {
            'batches_processed': 0,
            'paragraphs_imported': 0,
            'paragraphs_failed': 0,
            'start_time': time.time()
        }
        
        # Data from previous analysis
        self.panels_data = {}
        self.remaining_paragraphs = []
        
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
                    self.panels_data[panel['panel_id']] = panel['id']
                logger.info(f"✅ Loaded {len(self.panels_data)} panel mappings")
                return True
            return False
        except Exception as e:
            logger.error(f"❌ Error loading panels: {e}")
            return False
    
    def regenerate_paragraph_data(self):
        """Regenerate all paragraph data from XML files"""
        logger.info("📝 REGENERATING PARAGRAPH DATA FROM XML")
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
        
        logger.info(f"📊 Total paragraphs extracted: {len(all_paragraphs)}")
        
        # Calculate starting position (skip first 10,600 paragraphs)
        start_index = (self.start_batch - 1) * self.batch_size
        self.remaining_paragraphs = all_paragraphs[start_index:]
        
        logger.info(f"🎯 Resuming from paragraph {start_index + 1}")
        logger.info(f"📋 Remaining paragraphs to import: {len(self.remaining_paragraphs)}")
        
        return len(self.remaining_paragraphs) > 0
    
    def extract_paragraphs_from_xml(self, xml_file: Path, panel_id: str) -> List[ParagraphData]:
        """Extract paragraphs from XML file"""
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
            
            # Clean and parse XML
            content = content.replace('\x00', '')
            content = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', '', content)
            
            root = ET.fromstring(content)
            
            paragraphs = []
            paragraph_counter = 1
            
            def extract_from_element(element, level=1, parent_order=0):
                nonlocal paragraph_counter
                order = parent_order
                
                # Extract text content
                if element.text and element.text.strip():
                    text_content = element.text.strip()
                    if len(text_content) > 10:  # Only substantial content
                        paragraph = ParagraphData(
                            paragraph_id=f"P{paragraph_counter:04d}_{panel_id}",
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
                    if child.text and child.text.strip():
                        extract_from_element(child, level + 1, i)
            
            extract_from_element(root)
            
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
                            paragraph = ParagraphData(
                                paragraph_id=f"P{i+1:04d}_{panel_id}",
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
    
    def import_paragraph_batch(self, batch_paragraphs: List[ParagraphData], batch_num: int) -> int:
        """Import a batch of paragraphs"""
        imported_count = 0
        
        for paragraph in batch_paragraphs:
            # Get panel UUID
            panel_uuid = self.panels_data.get(paragraph.panel_id)
            if not panel_uuid:
                logger.warning(f"⚠️ Panel UUID not found for {paragraph.panel_id}")
                continue
            
            paragraph_dict = {
                'paragraph_id': paragraph.paragraph_id,
                'panel_id': panel_uuid,
                'level': paragraph.level,
                'order': paragraph.order,
                'style_name': paragraph.style_name,
                'content': paragraph.content,
                'selected_by_default': paragraph.selected_by_default
            }
            
            # Import with retry
            for attempt in range(self.max_retries):
                try:
                    response = self.session.post(
                        f"{self.base_url}/items/paragraphs",
                        json=paragraph_dict,
                        timeout=10
                    )
                    
                    if response.status_code in [200, 201]:
                        imported_count += 1
                        break
                    elif response.status_code == 400 and 'duplicate' in response.text.lower():
                        imported_count += 1  # Count duplicates as success
                        break
                    else:
                        if attempt == self.max_retries - 1:
                            logger.warning(f"⚠️ Failed to import {paragraph.paragraph_id}: {response.status_code}")
                            self.stats['paragraphs_failed'] += 1
                        
                except Exception as e:
                    if attempt == self.max_retries - 1:
                        logger.warning(f"⚠️ Error importing {paragraph.paragraph_id}: {e}")
                        self.stats['paragraphs_failed'] += 1
                    time.sleep(0.1)
        
        return imported_count
    
    def resume_import(self) -> bool:
        """Resume the paragraph import process"""
        logger.info(f"🚀 RESUMING PARAGRAPH IMPORT FROM BATCH {self.start_batch}")
        logger.info("="*60)
        
        if not self.remaining_paragraphs:
            logger.error("❌ No remaining paragraphs to import")
            return False
        
        total_batches = (len(self.remaining_paragraphs) + self.batch_size - 1) // self.batch_size
        logger.info(f"📊 Will process {total_batches} batches of {self.batch_size} paragraphs each")
        
        # Process in batches
        for batch_idx in range(0, len(self.remaining_paragraphs), self.batch_size):
            batch = self.remaining_paragraphs[batch_idx:batch_idx + self.batch_size]
            current_batch_num = self.start_batch + (batch_idx // self.batch_size)
            total_batch_num = 195  # Total estimated batches
            
            logger.info(f"\n📦 Processing batch {current_batch_num}/{total_batch_num} ({len(batch)} paragraphs)")
            
            # Import batch
            imported_count = self.import_paragraph_batch(batch, current_batch_num)
            
            self.stats['batches_processed'] += 1
            self.stats['paragraphs_imported'] += imported_count
            
            logger.info(f"   ✅ Batch {current_batch_num}: {imported_count}/{len(batch)} paragraphs imported")
            
            # Progress update every 10 batches
            if current_batch_num % 10 == 0:
                elapsed = time.time() - self.stats['start_time']
                rate = self.stats['paragraphs_imported'] / elapsed if elapsed > 0 else 0
                logger.info(f"   📈 Progress: {self.stats['paragraphs_imported']} total imported ({rate:.1f}/sec)")
            
            # Small delay between batches
            time.sleep(0.2)
            
            # Break if we've processed enough for this session (prevent another timeout)
            if self.stats['batches_processed'] >= 40:  # Process 40 batches (~4000 paragraphs) per session
                logger.info(f"⏸️ Pausing after {self.stats['batches_processed']} batches to prevent timeout")
                break
        
        return True
    
    def generate_resume_report(self):
        """Generate import resume report"""
        elapsed = time.time() - self.stats['start_time']
        
        logger.info(f"\n📊 RESUME IMPORT REPORT")
        logger.info("="*60)
        logger.info(f"⏱️ Duration: {elapsed:.1f} seconds")
        logger.info(f"📦 Batches processed: {self.stats['batches_processed']}")
        logger.info(f"✅ Paragraphs imported: {self.stats['paragraphs_imported']}")
        logger.info(f"❌ Paragraphs failed: {self.stats['paragraphs_failed']}")
        
        if elapsed > 0:
            rate = self.stats['paragraphs_imported'] / elapsed
            logger.info(f"📈 Import rate: {rate:.1f} paragraphs/second")
        
        # Check total count now
        try:
            response = self.session.get(f"{self.base_url}/items/paragraphs?aggregate[count]=*")
            if response.status_code == 200:
                current_total = int(response.json()['data'][0]['count'])
                logger.info(f"🎯 Current total paragraphs in database: {current_total:,}")
                
                if current_total > 10000:
                    logger.info("🎉 Successfully imported over 10,000 paragraphs!")
        except Exception as e:
            logger.error(f"Error checking final count: {e}")

def main():
    """Execute paragraph import resume"""
    logger.info("🔄 RESUMING PARAGRAPH IMPORT")
    logger.info("="*70)
    
    importer = ParagraphImportResume()
    
    # Step 1: Authenticate
    if not importer.authenticate():
        return 1
    
    # Step 2: Load panel mappings
    if not importer.load_panel_mapping():
        return 1
    
    # Step 3: Regenerate paragraph data
    if not importer.regenerate_paragraph_data():
        return 1
    
    # Step 4: Resume import
    success = importer.resume_import()
    
    # Step 5: Generate report
    importer.generate_resume_report()
    
    if success:
        logger.info("\n✅ PARAGRAPH IMPORT RESUME COMPLETE")
        return 0
    else:
        logger.error("\n❌ PARAGRAPH IMPORT RESUME FAILED")
        return 1

if __name__ == '__main__':
    exit(main())