#!/usr/bin/env python3
"""
Comprehensive Paragraph Import Integrity Validator
Verifies that all paragraphs from XML files are correctly imported without gaps or duplicates
"""

import os
import sys
import json
import logging
import requests
import psycopg2
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional, Set, Tuple
import time
from dataclasses import dataclass
import chardet
import re
from collections import defaultdict, Counter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ParagraphReference:
    """Reference paragraph data from XML source"""
    paragraph_id: str
    panel_id: str
    content_hash: str  # MD5 hash of content for comparison
    level: int
    order: int
    style_name: str
    content_preview: str  # First 100 chars for debugging

@dataclass
class ValidationResult:
    """Validation results summary"""
    total_expected: int
    total_imported: int
    missing_paragraphs: List[str]
    duplicate_paragraphs: List[str]
    content_mismatches: List[str]
    panel_distribution_issues: List[str]
    is_valid: bool

class ParagraphIntegrityValidator:
    """Comprehensive validator for paragraph import integrity"""
    
    def __init__(self):
        self.base_url = "http://localhost:8055"
        self.email = "admin@example.com"
        self.password = "password123"
        self.auth_token = None
        self.session = requests.Session()
        
        # Source data from XML files
        self.xml_paragraphs: Dict[str, ParagraphReference] = {}
        self.xml_by_panel: Dict[str, List[str]] = defaultdict(list)
        
        # Database data
        self.db_paragraphs: Dict[str, Dict] = {}
        self.db_by_panel: Dict[str, List[str]] = defaultdict(list)
        
        # Panel mapping
        self.panels_data = {}
        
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
        """Load panel UUID mapping from database"""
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
    
    def generate_content_hash(self, content: str) -> str:
        """Generate MD5 hash of content for comparison"""
        import hashlib
        return hashlib.md5(content.strip().encode('utf-8')).hexdigest()
    
    def extract_reference_paragraphs_from_xml(self):
        """Extract all paragraphs from XML files as reference"""
        logger.info("📝 EXTRACTING REFERENCE PARAGRAPHS FROM XML FILES")
        logger.info("="*60)
        
        locale_path = Path("/root/specificationGen/Locales/USA NFPA English DIV16")
        xml_files = [f for f in locale_path.glob("*.xml") if f.name not in ['Navigation.xml', 'SpecGen.xml']]
        
        total_paragraphs = 0
        
        for xml_file in sorted(xml_files):
            logger.info(f"🔍 Processing: {xml_file.name}")
            panel_id = xml_file.stem
            
            if panel_id not in self.panels_data:
                logger.warning(f"⚠️ Panel {panel_id} not found in database, skipping")
                continue
            
            paragraphs = self._extract_paragraphs_from_xml_file(xml_file, panel_id)
            
            for paragraph in paragraphs:
                self.xml_paragraphs[paragraph.paragraph_id] = paragraph
                self.xml_by_panel[panel_id].append(paragraph.paragraph_id)
            
            total_paragraphs += len(paragraphs)
            logger.info(f"   📋 Extracted {len(paragraphs)} paragraphs")
        
        logger.info(f"📊 Total reference paragraphs: {total_paragraphs}")
        logger.info(f"📊 Paragraphs by panel:")
        for panel_id, para_ids in self.xml_by_panel.items():
            panel_name = self.panels_data.get(panel_id, {}).get('name', 'Unknown')
            logger.info(f"   {panel_name}: {len(para_ids)} paragraphs")
        
        return total_paragraphs > 0
    
    def _extract_paragraphs_from_xml_file(self, xml_file: Path, panel_id: str) -> List[ParagraphReference]:
        """Extract paragraphs from a single XML file"""
        try:
            # Detect encoding
            with open(xml_file, 'rb') as f:
                raw_data = f.read(10240)
            
            encoding = 'utf-16le'
            if raw_data.startswith(b'\\xff\\xfe'):
                encoding = 'utf-16le'
            elif raw_data.startswith(b'\\xfe\\xff'):
                encoding = 'utf-16be'
            
            # Read and parse
            with open(xml_file, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read()
            
            # Clean and parse XML
            content = content.replace('\\x00', '')
            content = re.sub(r'[\\x00-\\x08\\x0B-\\x0C\\x0E-\\x1F\\x7F]', '', content)
            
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
                        paragraph_id = f"P{paragraph_counter:04d}_{panel_id}"
                        content_hash = self.generate_content_hash(text_content)
                        
                        paragraph = ParagraphReference(
                            paragraph_id=paragraph_id,
                            panel_id=panel_id,
                            content_hash=content_hash,
                            level=level,
                            order=order,
                            style_name=element.tag or "Normal",
                            content_preview=text_content[:100]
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
                            paragraph_id = f"P{i+1:04d}_{panel_id}"
                            content_hash = self.generate_content_hash(sentence)
                            
                            paragraph = ParagraphReference(
                                paragraph_id=paragraph_id,
                                panel_id=panel_id,
                                content_hash=content_hash,
                                level=1,
                                order=i+1,
                                style_name="Normal",
                                content_preview=sentence[:100]
                            )
                            paragraphs.append(paragraph)
            
            return paragraphs
            
        except Exception as e:
            logger.error(f"❌ Error processing {xml_file}: {e}")
            return []
    
    def load_database_paragraphs(self):
        """Load all paragraphs from database for comparison"""
        logger.info("📥 LOADING PARAGRAPHS FROM DATABASE")
        logger.info("="*60)
        
        try:
            # Connect directly to PostgreSQL for better performance
            conn = psycopg2.connect(
                host="localhost",
                port="5432", 
                database="specgen",
                user="postgres",
                password="password123"
            )
            cur = conn.cursor()
            
            # Get all paragraphs with panel information
            cur.execute("""
                SELECT 
                    p.paragraph_id,
                    p.content,
                    p.level,
                    p.order_field as order_value,
                    p.style_name,
                    p.date_created,
                    pan.panel_id as panel_id,
                    pan.name as panel_name
                FROM paragraphs p
                LEFT JOIN panels pan ON p.panel_id = pan.id
                ORDER BY p.date_created;
            """)
            
            rows = cur.fetchall()
            
            for row in rows:
                paragraph_id, content, level, order_val, style_name, date_created, panel_id, panel_name = row
                
                if content:
                    content_hash = self.generate_content_hash(content)
                else:
                    content_hash = ""
                
                self.db_paragraphs[paragraph_id] = {
                    'content': content or "",
                    'content_hash': content_hash,
                    'level': level or 1,
                    'order': order_val or 0,
                    'style_name': style_name or "Normal",
                    'panel_id': panel_id,
                    'panel_name': panel_name,
                    'date_created': date_created,
                    'content_preview': (content or "")[:100]
                }
                
                if panel_id:
                    self.db_by_panel[panel_id].append(paragraph_id)
            
            cur.close()
            conn.close()
            
            logger.info(f"📊 Loaded {len(self.db_paragraphs)} paragraphs from database")
            logger.info(f"📊 Database paragraphs by panel:")
            for panel_id, para_ids in self.db_by_panel.items():
                panel_name = self.panels_data.get(panel_id, {}).get('name', 'Unknown')
                logger.info(f"   {panel_name}: {len(para_ids)} paragraphs")
            
            return len(self.db_paragraphs) > 0
            
        except Exception as e:
            logger.error(f"❌ Error loading database paragraphs: {e}")
            return False
    
    def validate_paragraph_integrity(self) -> ValidationResult:
        """Perform comprehensive paragraph integrity validation"""
        logger.info("🔍 PERFORMING PARAGRAPH INTEGRITY VALIDATION")
        logger.info("="*60)
        
        missing_paragraphs = []
        duplicate_paragraphs = []
        content_mismatches = []
        panel_distribution_issues = []
        
        # Check for missing paragraphs (in XML but not in DB)
        logger.info("🔍 Checking for missing paragraphs...")
        for xml_id, xml_para in self.xml_paragraphs.items():
            if xml_id not in self.db_paragraphs:
                missing_paragraphs.append(f"{xml_id} (Panel: {xml_para.panel_id})")
        
        # Check for duplicate paragraphs in database
        logger.info("🔍 Checking for duplicate paragraphs...")
        paragraph_counts = Counter(self.db_paragraphs.keys())
        for para_id, count in paragraph_counts.items():
            if count > 1:
                duplicate_paragraphs.append(f"{para_id} (appears {count} times)")
        
        # Check for content mismatches (same ID, different content)
        logger.info("🔍 Checking for content mismatches...")
        for xml_id, xml_para in self.xml_paragraphs.items():
            if xml_id in self.db_paragraphs:
                db_para = self.db_paragraphs[xml_id]
                if xml_para.content_hash != db_para['content_hash']:
                    content_mismatches.append(
                        f"{xml_id}: XML hash={xml_para.content_hash[:8]}, "
                        f"DB hash={db_para['content_hash'][:8]}"
                    )
        
        # Check panel distribution
        logger.info("🔍 Checking panel distribution...")
        for panel_id in self.xml_by_panel.keys():
            xml_count = len(self.xml_by_panel[panel_id])
            db_count = len(self.db_by_panel.get(panel_id, []))
            
            if xml_count != db_count:
                panel_name = self.panels_data.get(panel_id, {}).get('name', 'Unknown')
                panel_distribution_issues.append(
                    f"{panel_name}: Expected {xml_count}, Got {db_count} "
                    f"(Difference: {xml_count - db_count})"
                )
        
        # Create validation result
        result = ValidationResult(
            total_expected=len(self.xml_paragraphs),
            total_imported=len(self.db_paragraphs),
            missing_paragraphs=missing_paragraphs,
            duplicate_paragraphs=duplicate_paragraphs,
            content_mismatches=content_mismatches,
            panel_distribution_issues=panel_distribution_issues,
            is_valid=(
                len(missing_paragraphs) == 0 and
                len(duplicate_paragraphs) == 0 and
                len(content_mismatches) == 0 and
                len(panel_distribution_issues) == 0
            )
        )
        
        return result
    
    def generate_integrity_report(self, result: ValidationResult):
        """Generate comprehensive integrity validation report"""
        logger.info("📋 GENERATING INTEGRITY VALIDATION REPORT")
        logger.info("="*60)
        
        # Summary
        logger.info(f"📊 VALIDATION SUMMARY:")
        logger.info(f"   Expected paragraphs: {result.total_expected:,}")
        logger.info(f"   Imported paragraphs: {result.total_imported:,}")
        logger.info(f"   Missing paragraphs: {len(result.missing_paragraphs)}")
        logger.info(f"   Duplicate paragraphs: {len(result.duplicate_paragraphs)}")
        logger.info(f"   Content mismatches: {len(result.content_mismatches)}")
        logger.info(f"   Panel distribution issues: {len(result.panel_distribution_issues)}")
        
        if result.is_valid:
            logger.info("✅ PARAGRAPH IMPORT INTEGRITY: VALID")
        else:
            logger.error("❌ PARAGRAPH IMPORT INTEGRITY: INVALID")
        
        # Detailed issues
        if result.missing_paragraphs:
            logger.warning(f"⚠️ MISSING PARAGRAPHS ({len(result.missing_paragraphs)}):")
            for missing in result.missing_paragraphs[:20]:  # Show first 20
                logger.warning(f"   {missing}")
            if len(result.missing_paragraphs) > 20:
                logger.warning(f"   ... and {len(result.missing_paragraphs) - 20} more")
        
        if result.duplicate_paragraphs:
            logger.warning(f"⚠️ DUPLICATE PARAGRAPHS ({len(result.duplicate_paragraphs)}):")
            for duplicate in result.duplicate_paragraphs[:10]:  # Show first 10
                logger.warning(f"   {duplicate}")
        
        if result.content_mismatches:
            logger.warning(f"⚠️ CONTENT MISMATCHES ({len(result.content_mismatches)}):")
            for mismatch in result.content_mismatches[:10]:  # Show first 10
                logger.warning(f"   {mismatch}")
        
        if result.panel_distribution_issues:
            logger.warning(f"⚠️ PANEL DISTRIBUTION ISSUES ({len(result.panel_distribution_issues)}):")
            for issue in result.panel_distribution_issues:
                logger.warning(f"   {issue}")
        
        # Save detailed report
        report_data = {
            'timestamp': time.time(),
            'validation_summary': {
                'total_expected': result.total_expected,
                'total_imported': result.total_imported,
                'is_valid': result.is_valid,
                'missing_count': len(result.missing_paragraphs),
                'duplicate_count': len(result.duplicate_paragraphs),
                'mismatch_count': len(result.content_mismatches),
                'panel_issues_count': len(result.panel_distribution_issues)
            },
            'detailed_issues': {
                'missing_paragraphs': result.missing_paragraphs,
                'duplicate_paragraphs': result.duplicate_paragraphs,
                'content_mismatches': result.content_mismatches,
                'panel_distribution_issues': result.panel_distribution_issues
            },
            'panel_distribution': {
                panel_id: {
                    'expected': len(self.xml_by_panel.get(panel_id, [])),
                    'imported': len(self.db_by_panel.get(panel_id, [])),
                    'panel_name': self.panels_data.get(panel_id, {}).get('name', 'Unknown')
                }
                for panel_id in set(list(self.xml_by_panel.keys()) + list(self.db_by_panel.keys()))
            }
        }
        
        report_file = Path('/root/specgen/paragraph_integrity_report.json')
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        logger.info(f"📄 Detailed report saved: {report_file}")
        
        return result.is_valid

def main():
    """Execute paragraph integrity validation"""
    logger.info("🔍 STARTING PARAGRAPH INTEGRITY VALIDATION")
    logger.info("="*70)
    
    validator = ParagraphIntegrityValidator()
    
    # Step 1: Authenticate
    if not validator.authenticate():
        return 1
    
    # Step 2: Load panel mappings
    if not validator.load_panel_mapping():
        return 1
    
    # Step 3: Extract reference paragraphs from XML
    if not validator.extract_reference_paragraphs_from_xml():
        return 1
    
    # Step 4: Load database paragraphs
    if not validator.load_database_paragraphs():
        return 1
    
    # Step 5: Validate integrity
    result = validator.validate_paragraph_integrity()
    
    # Step 6: Generate report
    is_valid = validator.generate_integrity_report(result)
    
    logger.info("\\n" + "="*70)
    logger.info("🎯 PARAGRAPH INTEGRITY VALIDATION COMPLETE")
    logger.info("="*70)
    
    if is_valid:
        logger.info("✅ ALL PARAGRAPHS IMPORTED CORRECTLY")
        return 0
    else:
        logger.error("❌ PARAGRAPH IMPORT INTEGRITY ISSUES DETECTED")
        return 1

if __name__ == '__main__':
    exit(main())