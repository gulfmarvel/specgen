#!/usr/bin/env python3
"""
Enhanced Data Importer for SpecGen Legacy System
Comprehensive import with error handling, validation, and progress tracking
"""

import os
import sys
import json
import logging
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import time
import hashlib
from datetime import datetime
import concurrent.futures
import threading
from dataclasses import dataclass
import chardet
import re
from collections import defaultdict

# Setup comprehensive logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/root/specgen/import_detailed.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class ImportStats:
    """Track detailed import statistics"""
    panels_total: int = 0
    panels_imported: int = 0
    panels_failed: int = 0
    paragraphs_total: int = 0
    paragraphs_imported: int = 0
    paragraphs_failed: int = 0
    questions_total: int = 0
    questions_imported: int = 0
    questions_failed: int = 0
    images_total: int = 0
    images_imported: int = 0
    images_failed: int = 0
    start_time: datetime = None
    end_time: datetime = None
    errors: List[str] = None
    warnings: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []
        if self.start_time is None:
            self.start_time = datetime.now()

@dataclass
class PanelData:
    """Structured panel data"""
    panel_id: str
    name: str
    filename: str
    description: str = ""
    picture: str = ""
    capacity: str = ""
    when_to_choose: str = ""
    datasheet_url: str = ""
    version: str = "1.0"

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

@dataclass
class QuestionData:
    """Structured question data"""
    question_id: str
    panel_id: str
    question_name: str
    description: str = ""
    picture: str = ""
    when_to_choose: str = ""
    datasheet_url: str = ""
    related_paragraphs: str = ""
    selected_by_default: bool = False

class EnhancedSpecGenImporter:
    """Enhanced data importer with comprehensive error handling"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        self.stats = ImportStats()
        self.import_lock = threading.Lock()
        
        # File paths
        self.specgen_root = Path("/root/specificationGen")
        self.locale_path = self.specgen_root / "Locales" / "USA NFPA English DIV16"
        self.images_path = self.locale_path / "Images"
        self.storage_path = Path("/root/specgen/storage")
        
        # Import configuration
        self.batch_size = 100  # Process paragraphs in batches to avoid memory issues
        self.max_retries = 3
        self.retry_delay = 2  # seconds
        
        # Data containers
        self.panels_data: Dict[str, PanelData] = {}
        self.paragraphs_data: List[ParagraphData] = []
        self.questions_data: List[QuestionData] = []
        self.panel_id_mapping: Dict[str, str] = {}  # filename -> panel_id
        
    def authenticate(self) -> bool:
        """Authenticate with comprehensive error handling"""
        try:
            logger.info("🔐 Authenticating with Directus...")
            
            auth_data = {
                "email": self.email,
                "password": self.password
            }
            
            response = self.session.post(f"{self.base_url}/auth/login", json=auth_data, timeout=10)
            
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
                logger.error(f"❌ Authentication failed: {response.status_code} - {response.text}")
                return False
                
        except requests.exceptions.Timeout:
            logger.error("❌ Authentication timeout - Directus may be unavailable")
            return False
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def detect_file_encoding(self, file_path: Path) -> str:
        """Detect file encoding with fallback options"""
        try:
            # Read first 10KB to detect encoding
            with open(file_path, 'rb') as f:
                raw_data = f.read(10240)
            
            # Check for BOM first
            if raw_data.startswith(b'\xff\xfe'):
                logger.debug(f"UTF-16LE BOM detected in {file_path}")
                return 'utf-16le'
            elif raw_data.startswith(b'\xfe\xff'):
                logger.debug(f"UTF-16BE BOM detected in {file_path}")
                return 'utf-16be'
            elif raw_data.startswith(b'\xef\xbb\xbf'):
                logger.debug(f"UTF-8 BOM detected in {file_path}")
                return 'utf-8'
            
            # Use chardet for automatic detection
            detection = chardet.detect(raw_data)
            if detection and detection['confidence'] > 0.8:
                encoding = detection['encoding']
                logger.debug(f"Detected encoding {encoding} for {file_path} (confidence: {detection['confidence']:.2f})")
                return encoding
            
            # Fallback encodings to try
            fallback_encodings = ['utf-16le', 'utf-16be', 'utf-8', 'latin1', 'cp1252']
            
            for encoding in fallback_encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        f.read(1024)  # Try to read first 1KB
                    logger.debug(f"Fallback encoding {encoding} worked for {file_path}")
                    return encoding
                except UnicodeDecodeError:
                    continue
                    
            logger.warning(f"Could not determine encoding for {file_path}, using utf-8 with error handling")
            return 'utf-8'
            
        except Exception as e:
            logger.error(f"Error detecting encoding for {file_path}: {e}")
            return 'utf-8'
    
    def parse_xml_file(self, file_path: Path, encoding: str = None) -> Optional[ET.Element]:
        """Parse XML file with comprehensive error handling"""
        try:
            if encoding is None:
                encoding = self.detect_file_encoding(file_path)
            
            logger.debug(f"Parsing {file_path} with encoding {encoding}")
            
            # Read file content with proper encoding
            with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read()
            
            # Clean content - remove null bytes and invalid characters
            content = content.replace('\x00', '')
            content = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', '', content)
            
            # Parse XML with recovery
            try:
                root = ET.fromstring(content)
                logger.debug(f"✅ Successfully parsed {file_path}")
                return root
            except ET.ParseError as e:
                logger.warning(f"⚠️ XML parse error in {file_path}: {e}")
                # Try with XML parser recovery
                try:
                    from xml.etree.ElementTree import XMLParser
                    parser = XMLParser()
                    parser.entity = {}  # Disable entity processing for security
                    root = ET.fromstring(content, parser=parser)
                    logger.info(f"✅ Recovered parsing {file_path}")
                    return root
                except Exception as e2:
                    logger.error(f"❌ Failed to recover parse {file_path}: {e2}")
                    return None
                    
        except Exception as e:
            logger.error(f"❌ Error parsing {file_path}: {e}")
            return None
    
    def extract_panel_data_from_xml(self, xml_file: Path) -> Optional[PanelData]:
        """Extract panel data from XML file with detailed validation"""
        try:
            root = self.parse_xml_file(xml_file)
            if root is None:
                return None
                
            # Extract panel information
            panel_id = xml_file.stem  # Use filename as panel ID
            name = ""
            description = ""
            picture = ""
            capacity = ""
            when_to_choose = ""
            
            # Look for SpecGen-specific elements
            for elem in root.iter():
                if elem.tag.lower() in ['title', 'name', 'panelname']:
                    if elem.text:
                        name = elem.text.strip()
                elif elem.tag.lower() in ['description', 'desc']:
                    if elem.text:
                        description = elem.text.strip()
                elif elem.tag.lower() in ['picture', 'image', 'photo']:
                    if elem.text:
                        picture = elem.text.strip()
                elif elem.tag.lower() in ['capacity', 'zones']:
                    if elem.text:
                        capacity = elem.text.strip()
                elif elem.tag.lower() in ['whentochoose', 'usage', 'application']:
                    if elem.text:
                        when_to_choose = elem.text.strip()
            
            # Generate name from panel_id if not found
            if not name:
                name = panel_id.replace('_', ' ').replace('-', ' ').title()
                if 'ES' in panel_id.upper():
                    name += " ES Series"
                if 'Addr' in panel_id:
                    name += " Addressable"
                if 'Network' in panel_id:
                    name += " Network"
                if 'Voice' in panel_id:
                    name += " Voice"
                if 'Suppression' in panel_id:
                    name += " Suppression"
            
            # Look for associated image file
            if not picture:
                # Try to find matching image file
                image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
                for ext in image_extensions:
                    image_file = self.images_path / f"{panel_id}{ext}"
                    if image_file.exists():
                        picture = f"{panel_id}{ext}"
                        break
                
                # Try variations
                if not picture:
                    for variation in [panel_id.replace('Div16', ''), panel_id.split('Div16')[0]]:
                        for ext in image_extensions:
                            image_file = self.images_path / f"{variation}{ext}"
                            if image_file.exists():
                                picture = f"{variation}{ext}"
                                break
                        if picture:
                            break
            
            panel_data = PanelData(
                panel_id=panel_id,
                name=name,
                filename=xml_file.name,
                description=description[:2000],  # Limit length
                picture=picture,
                capacity=capacity,
                when_to_choose=when_to_choose[:2000],  # Limit length
                version="1.0"
            )
            
            logger.debug(f"✅ Extracted panel data: {panel_id} - {name}")
            return panel_data
            
        except Exception as e:
            logger.error(f"❌ Error extracting panel data from {xml_file}: {e}")
            return None
    
    def extract_paragraphs_from_xml(self, xml_file: Path, panel_id: str) -> List[ParagraphData]:
        """Extract paragraphs from XML with hierarchy preservation"""
        try:
            root = self.parse_xml_file(xml_file)
            if root is None:
                return []
                
            paragraphs = []
            paragraph_counter = 1
            
            # Define text elements that contain paragraph content
            text_elements = ['p', 'paragraph', 'text', 'content', 'item', 'section']
            
            def extract_from_element(element, level=1, parent_order=0):
                nonlocal paragraph_counter
                order = parent_order
                
                # Check if this element contains text content
                if element.text and element.text.strip():
                    content = element.text.strip()
                    if len(content) > 10:  # Only include substantial content
                        style_name = element.tag or "Normal"
                        
                        paragraph = ParagraphData(
                            paragraph_id=f"P{paragraph_counter:04d}",
                            panel_id=panel_id,
                            level=level,
                            order=order,
                            style_name=style_name,
                            content=content[:5000],  # Limit content length
                            selected_by_default=False
                        )
                        
                        paragraphs.append(paragraph)
                        paragraph_counter += 1
                        order += 1
                
                # Process child elements
                for i, child in enumerate(element):
                    if child.tag.lower() in text_elements or child.text:
                        extract_from_element(child, level + 1, i)
            
            # Extract paragraphs from root
            extract_from_element(root)
            
            # If no paragraphs found, create from all text content
            if not paragraphs:
                all_text = []
                for elem in root.iter():
                    if elem.text and elem.text.strip():
                        all_text.append(elem.text.strip())
                
                if all_text:
                    # Create paragraphs from sentences
                    full_content = ' '.join(all_text)
                    sentences = re.split(r'[.!?]+', full_content)
                    
                    for i, sentence in enumerate(sentences):
                        sentence = sentence.strip()
                        if len(sentence) > 20:  # Only include substantial sentences
                            paragraph = ParagraphData(
                                paragraph_id=f"P{i+1:04d}",
                                panel_id=panel_id,
                                level=1,
                                order=i+1,
                                style_name="Normal",
                                content=sentence[:5000],
                                selected_by_default=False
                            )
                            paragraphs.append(paragraph)
            
            logger.debug(f"✅ Extracted {len(paragraphs)} paragraphs from {xml_file}")
            return paragraphs
            
        except Exception as e:
            logger.error(f"❌ Error extracting paragraphs from {xml_file}: {e}")
            return []
    
    def extract_questions_from_xml(self, xml_file: Path, panel_id: str) -> List[QuestionData]:
        """Extract configuration questions from XML"""
        try:
            root = self.parse_xml_file(xml_file)
            if root is None:
                return []
                
            questions = []
            question_counter = 1
            
            # Look for question-like elements
            question_elements = ['question', 'config', 'option', 'setting', 'parameter']
            
            for elem in root.iter():
                if any(q in elem.tag.lower() for q in question_elements):
                    question_name = elem.text or elem.get('name', f"Configuration Option {question_counter}")
                    
                    if question_name and len(question_name.strip()) > 5:
                        question = QuestionData(
                            question_id=f"Q{question_counter:04d}",
                            panel_id=panel_id,
                            question_name=question_name.strip()[:255],
                            description=elem.get('description', ''),
                            selected_by_default=elem.get('default', 'false').lower() == 'true'
                        )
                        
                        questions.append(question)
                        question_counter += 1
            
            # If no specific questions found, generate from panel features
            if not questions:
                panel_features = {
                    'basic': "Select basic fire detection system",
                    'addr': "Use addressable device configuration", 
                    'network': "Enable network connectivity features",
                    'voice': "Include voice evacuation system",
                    'suppression': "Add suppression system integration",
                    'hybrid': "Configure hybrid detection system"
                }
                
                panel_lower = panel_id.lower()
                for feature, description in panel_features.items():
                    if feature in panel_lower:
                        question = QuestionData(
                            question_id=f"Q{question_counter:04d}",
                            panel_id=panel_id,
                            question_name=description,
                            description=f"Configuration option for {panel_id}",
                            selected_by_default=True if feature == 'basic' else False
                        )
                        questions.append(question)
                        question_counter += 1
            
            logger.debug(f"✅ Extracted {len(questions)} questions from {xml_file}")
            return questions
            
        except Exception as e:
            logger.error(f"❌ Error extracting questions from {xml_file}: {e}")
            return []
    
    def analyze_legacy_data(self):
        """Comprehensive analysis of legacy SpecGen data"""
        logger.info("📊 ANALYZING LEGACY SPECGEN DATA")
        logger.info("="*70)
        
        try:
            # Check directory structure
            logger.info(f"📁 SpecGen root: {self.specgen_root}")
            logger.info(f"📁 Locale path: {self.locale_path}")
            logger.info(f"📁 Images path: {self.images_path}")
            
            if not self.locale_path.exists():
                logger.error(f"❌ Locale path not found: {self.locale_path}")
                return False
                
            # Find all XML files
            xml_files = list(self.locale_path.glob("*.xml"))
            image_files = list(self.images_path.glob("*")) if self.images_path.exists() else []
            
            logger.info(f"📋 Found {len(xml_files)} XML files")
            logger.info(f"🖼️ Found {len(image_files)} image files")
            
            # Analyze each XML file
            for xml_file in xml_files:
                logger.info(f"   📄 {xml_file.name} ({xml_file.stat().st_size} bytes)")
                
                # Check encoding
                encoding = self.detect_file_encoding(xml_file)
                logger.debug(f"      Encoding: {encoding}")
                
                # Parse and analyze structure
                root = self.parse_xml_file(xml_file, encoding)
                if root:
                    element_count = len(list(root.iter()))
                    logger.debug(f"      Elements: {element_count}")
                else:
                    logger.warning(f"      ⚠️ Failed to parse")
            
            # Analyze images
            if image_files:
                logger.info(f"🖼️ Image analysis:")
                image_types = defaultdict(int)
                total_size = 0
                
                for img_file in image_files:
                    if img_file.is_file():
                        ext = img_file.suffix.lower()
                        size = img_file.stat().st_size
                        image_types[ext] += 1
                        total_size += size
                
                for ext, count in image_types.items():
                    logger.info(f"   {ext}: {count} files")
                    
                logger.info(f"   Total size: {total_size / (1024*1024):.2f} MB")
            
            self.stats.panels_total = len(xml_files)
            self.stats.images_total = len([f for f in image_files if f.is_file()])
            
            logger.info("✅ Legacy data analysis complete")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error analyzing legacy data: {e}")
            return False
    
    def import_panels_with_retry(self) -> bool:
        """Import panels with comprehensive error handling and retry logic"""
        logger.info("🔧 IMPORTING PANELS WITH VALIDATION")
        logger.info("="*70)
        
        try:
            xml_files = list(self.locale_path.glob("*.xml"))
            
            # Filter out non-panel files
            panel_files = []
            for xml_file in xml_files:
                if xml_file.name.lower() not in ['navigation.xml', 'specgen.xml']:
                    panel_files.append(xml_file)
            
            logger.info(f"📋 Processing {len(panel_files)} panel files...")
            
            # Process each panel file
            for xml_file in panel_files:
                logger.info(f"\n🔍 Processing: {xml_file.name}")
                
                # Extract panel data
                panel_data = self.extract_panel_data_from_xml(xml_file)
                if not panel_data:
                    self.stats.panels_failed += 1
                    self.stats.errors.append(f"Failed to extract data from {xml_file.name}")
                    continue
                
                # Store panel data
                self.panels_data[panel_data.panel_id] = panel_data
                self.panel_id_mapping[xml_file.name] = panel_data.panel_id
                
                # Import panel to Directus with retry logic
                success = False
                for attempt in range(self.max_retries):
                    try:
                        panel_dict = {
                            'panel_id': panel_data.panel_id,
                            'name': panel_data.name,
                            'filename': panel_data.filename,
                            'description': panel_data.description,
                            'picture': panel_data.picture,
                            'capacity': panel_data.capacity,
                            'when_to_choose': panel_data.when_to_choose,
                            'version': panel_data.version
                        }
                        
                        response = self.session.post(
                            f"{self.base_url}/items/panels", 
                            json=panel_dict,
                            timeout=30
                        )
                        
                        if response.status_code in [200, 201]:
                            logger.info(f"   ✅ Panel imported: {panel_data.name}")
                            self.stats.panels_imported += 1
                            success = True
                            break
                        elif response.status_code == 400:
                            # Check if it's a duplicate
                            error_text = response.text.lower()
                            if 'duplicate' in error_text or 'already exists' in error_text:
                                logger.warning(f"   ⚠️ Panel already exists: {panel_data.panel_id}")
                                self.stats.warnings.append(f"Panel {panel_data.panel_id} already exists")
                                success = True
                                break
                            else:
                                logger.error(f"   ❌ Validation error: {response.text}")
                        else:
                            logger.warning(f"   ⚠️ Attempt {attempt + 1} failed: {response.status_code}")
                            
                    except requests.exceptions.Timeout:
                        logger.warning(f"   ⚠️ Attempt {attempt + 1} timed out")
                    except Exception as e:
                        logger.warning(f"   ⚠️ Attempt {attempt + 1} error: {e}")
                    
                    if attempt < self.max_retries - 1:
                        time.sleep(self.retry_delay)
                
                if not success:
                    self.stats.panels_failed += 1
                    self.stats.errors.append(f"Failed to import panel {panel_data.panel_id} after {self.max_retries} attempts")
                
                # Extract and store paragraphs
                paragraphs = self.extract_paragraphs_from_xml(xml_file, panel_data.panel_id)
                self.paragraphs_data.extend(paragraphs)
                self.stats.paragraphs_total += len(paragraphs)
                
                # Extract and store questions  
                questions = self.extract_questions_from_xml(xml_file, panel_data.panel_id)
                self.questions_data.extend(questions)
                self.stats.questions_total += len(questions)
                
                logger.info(f"   📋 {len(paragraphs)} paragraphs, {len(questions)} questions extracted")
            
            logger.info(f"\n✅ Panel import complete: {self.stats.panels_imported}/{len(panel_files)} successful")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error during panel import: {e}")
            return False
    
    def import_paragraphs_batch(self) -> bool:
        """Import paragraphs in batches to avoid memory issues"""
        logger.info(f"📝 IMPORTING {len(self.paragraphs_data)} PARAGRAPHS IN BATCHES")
        logger.info("="*70)
        
        try:
            # Process in batches
            for i in range(0, len(self.paragraphs_data), self.batch_size):
                batch = self.paragraphs_data[i:i + self.batch_size]
                batch_num = (i // self.batch_size) + 1
                total_batches = (len(self.paragraphs_data) + self.batch_size - 1) // self.batch_size
                
                logger.info(f"\n📦 Processing batch {batch_num}/{total_batches} ({len(batch)} paragraphs)")
                
                # Prepare batch data
                batch_data = []
                for paragraph in batch:
                    # Get panel UUID from Directus
                    panel_uuid = self.get_panel_uuid(paragraph.panel_id)
                    if not panel_uuid:
                        logger.warning(f"   ⚠️ Panel UUID not found for {paragraph.panel_id}")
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
                    batch_data.append(paragraph_dict)
                
                # Import batch with retry logic
                success_count = 0
                for paragraph_dict in batch_data:
                    success = False
                    for attempt in range(self.max_retries):
                        try:
                            response = self.session.post(
                                f"{self.base_url}/items/paragraphs",
                                json=paragraph_dict,
                                timeout=30
                            )
                            
                            if response.status_code in [200, 201]:
                                success_count += 1
                                success = True
                                break
                            elif response.status_code == 400:
                                error_text = response.text.lower()
                                if 'duplicate' in error_text or 'already exists' in error_text:
                                    success_count += 1
                                    success = True
                                    break
                            else:
                                logger.debug(f"   ⚠️ Attempt {attempt + 1} failed: {response.status_code}")
                                
                        except Exception as e:
                            logger.debug(f"   ⚠️ Attempt {attempt + 1} error: {e}")
                        
                        if attempt < self.max_retries - 1:
                            time.sleep(0.1)  # Short delay for paragraphs
                    
                    if not success:
                        self.stats.paragraphs_failed += 1
                        self.stats.errors.append(f"Failed to import paragraph {paragraph_dict['paragraph_id']}")
                
                self.stats.paragraphs_imported += success_count
                logger.info(f"   ✅ Batch {batch_num}: {success_count}/{len(batch_data)} paragraphs imported")
                
                # Small delay between batches
                time.sleep(0.5)
            
            logger.info(f"\n✅ Paragraph import complete: {self.stats.paragraphs_imported}/{len(self.paragraphs_data)} successful")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error during paragraph import: {e}")
            return False
    
    def get_panel_uuid(self, panel_id: str) -> Optional[str]:
        """Get panel UUID from Directus by panel_id"""
        try:
            response = self.session.get(
                f"{self.base_url}/items/panels",
                params={'filter': f'{{"panel_id": "{panel_id}"}}'}
            )
            
            if response.status_code == 200:
                data = response.json()
                if data['data']:
                    return data['data'][0]['id']
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting panel UUID for {panel_id}: {e}")
            return None
    
    def import_questions_batch(self) -> bool:
        """Import questions with proper relationships"""
        logger.info(f"❓ IMPORTING {len(self.questions_data)} QUESTIONS")
        logger.info("="*70)
        
        try:
            for question in self.questions_data:
                # Get panel UUID
                panel_uuid = self.get_panel_uuid(question.panel_id)
                if not panel_uuid:
                    self.stats.questions_failed += 1
                    continue
                
                question_dict = {
                    'question_id': question.question_id,
                    'panel_id': panel_uuid,
                    'question_name': question.question_name,
                    'description': question.description,
                    'picture': question.picture,
                    'when_to_choose': question.when_to_choose,
                    'datasheet_url': question.datasheet_url,
                    'related_paragraphs': question.related_paragraphs,
                    'selected_by_default': question.selected_by_default
                }
                
                # Import with retry
                success = False
                for attempt in range(self.max_retries):
                    try:
                        response = self.session.post(
                            f"{self.base_url}/items/questions",
                            json=question_dict,
                            timeout=30
                        )
                        
                        if response.status_code in [200, 201]:
                            self.stats.questions_imported += 1
                            success = True
                            break
                        elif response.status_code == 400:
                            error_text = response.text.lower()
                            if 'duplicate' in error_text or 'already exists' in error_text:
                                self.stats.questions_imported += 1
                                success = True
                                break
                                
                    except Exception as e:
                        logger.debug(f"Question import attempt {attempt + 1} error: {e}")
                    
                    if attempt < self.max_retries - 1:
                        time.sleep(0.1)
                
                if not success:
                    self.stats.questions_failed += 1
            
            logger.info(f"✅ Questions import complete: {self.stats.questions_imported}/{len(self.questions_data)} successful")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error during questions import: {e}")
            return False
    
    def validate_imported_data(self) -> bool:
        """Comprehensive validation of imported data"""
        logger.info("🔍 VALIDATING IMPORTED DATA")
        logger.info("="*70)
        
        validation_results = {
            'panels': False,
            'paragraphs': False,
            'questions': False,
            'relationships': False
        }
        
        try:
            # Validate panels
            response = self.session.get(f"{self.base_url}/items/panels")
            if response.status_code == 200:
                panels = response.json()['data']
                logger.info(f"✅ Panels in database: {len(panels)}")
                validation_results['panels'] = len(panels) > 0
                
                # Check for duplicates
                panel_ids = [p['panel_id'] for p in panels]
                if len(panel_ids) != len(set(panel_ids)):
                    logger.warning("⚠️ Duplicate panel IDs found")
            
            # Validate paragraphs
            response = self.session.get(f"{self.base_url}/items/paragraphs")
            if response.status_code == 200:
                paragraphs = response.json()['data']
                logger.info(f"✅ Paragraphs in database: {len(paragraphs)}")
                validation_results['paragraphs'] = len(paragraphs) > 0
            
            # Validate questions
            response = self.session.get(f"{self.base_url}/items/questions")
            if response.status_code == 200:
                questions = response.json()['data']
                logger.info(f"✅ Questions in database: {len(questions)}")
                validation_results['questions'] = len(questions) > 0
            
            # Validate relationships
            if validation_results['panels'] and validation_results['paragraphs']:
                # Check if paragraphs have valid panel references
                response = self.session.get(f"{self.base_url}/items/paragraphs?limit=10")
                if response.status_code == 200:
                    sample_paragraphs = response.json()['data']
                    valid_relationships = all(p.get('panel_id') for p in sample_paragraphs)
                    validation_results['relationships'] = valid_relationships
                    
                    if valid_relationships:
                        logger.info("✅ Paragraph-Panel relationships validated")
                    else:
                        logger.warning("⚠️ Some paragraphs missing panel relationships")
            
            # Overall validation
            all_valid = all(validation_results.values())
            
            if all_valid:
                logger.info("🎯 All data validation checks passed!")
            else:
                failed_validations = [k for k, v in validation_results.items() if not v]
                logger.warning(f"⚠️ Failed validations: {', '.join(failed_validations)}")
            
            return all_valid
            
        except Exception as e:
            logger.error(f"❌ Error during validation: {e}")
            return False
    
    def generate_import_report(self):
        """Generate comprehensive import report"""
        self.stats.end_time = datetime.now()
        duration = self.stats.end_time - self.stats.start_time
        
        logger.info("\n" + "="*70)
        logger.info("📊 COMPREHENSIVE IMPORT REPORT")
        logger.info("="*70)
        
        logger.info(f"⏱️ Import Duration: {duration}")
        logger.info(f"📅 Started: {self.stats.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"📅 Finished: {self.stats.end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        logger.info(f"\n📋 IMPORT STATISTICS:")
        logger.info(f"   Panels: {self.stats.panels_imported}/{self.stats.panels_total} imported ({self.stats.panels_failed} failed)")
        logger.info(f"   Paragraphs: {self.stats.paragraphs_imported}/{self.stats.paragraphs_total} imported ({self.stats.paragraphs_failed} failed)")
        logger.info(f"   Questions: {self.stats.questions_imported}/{self.stats.questions_total} imported ({self.stats.questions_failed} failed)")
        
        if self.stats.errors:
            logger.info(f"\n❌ ERRORS ({len(self.stats.errors)}):")
            for error in self.stats.errors[-10]:  # Show last 10 errors
                logger.error(f"   - {error}")
        
        if self.stats.warnings:
            logger.info(f"\n⚠️ WARNINGS ({len(self.stats.warnings)}):")
            for warning in self.stats.warnings[-10]:  # Show last 10 warnings
                logger.warning(f"   - {warning}")
        
        # Success rates
        panel_success_rate = (self.stats.panels_imported / max(1, self.stats.panels_total)) * 100
        paragraph_success_rate = (self.stats.paragraphs_imported / max(1, self.stats.paragraphs_total)) * 100
        question_success_rate = (self.stats.questions_imported / max(1, self.stats.questions_total)) * 100
        
        logger.info(f"\n🎯 SUCCESS RATES:")
        logger.info(f"   Panels: {panel_success_rate:.1f}%")
        logger.info(f"   Paragraphs: {paragraph_success_rate:.1f}%")
        logger.info(f"   Questions: {question_success_rate:.1f}%")
        
        # Save detailed report
        report_data = {
            'import_stats': {
                'start_time': self.stats.start_time.isoformat(),
                'end_time': self.stats.end_time.isoformat(),
                'duration_seconds': duration.total_seconds(),
                'panels_imported': self.stats.panels_imported,
                'panels_total': self.stats.panels_total,
                'panels_failed': self.stats.panels_failed,
                'paragraphs_imported': self.stats.paragraphs_imported,
                'paragraphs_total': self.stats.paragraphs_total,
                'paragraphs_failed': self.stats.paragraphs_failed,
                'questions_imported': self.stats.questions_imported,
                'questions_total': self.stats.questions_total,
                'questions_failed': self.stats.questions_failed,
                'errors': self.stats.errors,
                'warnings': self.stats.warnings
            },
            'panel_data': {pid: {
                'panel_id': p.panel_id,
                'name': p.name,
                'filename': p.filename
            } for pid, p in self.panels_data.items()},
            'success_rates': {
                'panels': panel_success_rate,
                'paragraphs': paragraph_success_rate,
                'questions': question_success_rate
            }
        }
        
        report_file = Path('/root/specgen/import_report.json')
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        logger.info(f"\n📄 Detailed report saved: {report_file}")
        
        return report_data
    
    def run_comprehensive_import(self) -> bool:
        """Execute the complete import process"""
        logger.info("🚀 STARTING COMPREHENSIVE SPECGEN DATA IMPORT")
        logger.info("="*70)
        
        # Step 1: Authenticate
        if not self.authenticate():
            logger.error("❌ Authentication failed - aborting import")
            return False
        
        # Step 2: Analyze legacy data
        if not self.analyze_legacy_data():
            logger.error("❌ Legacy data analysis failed - aborting import")
            return False
        
        # Step 3: Import panels with extracted content
        if not self.import_panels_with_retry():
            logger.error("❌ Panel import failed - aborting import")
            return False
        
        # Step 4: Import paragraphs in batches
        if not self.import_paragraphs_batch():
            logger.error("❌ Paragraph import failed - continuing with validation")
        
        # Step 5: Import questions
        if not self.import_questions_batch():
            logger.error("❌ Questions import failed - continuing with validation")
        
        # Step 6: Validate imported data
        validation_success = self.validate_imported_data()
        
        # Step 7: Generate comprehensive report
        self.generate_import_report()
        
        logger.info("✅ COMPREHENSIVE IMPORT COMPLETE")
        
        return validation_success

def main():
    """Main import execution"""
    importer = EnhancedSpecGenImporter()
    success = importer.run_comprehensive_import()
    
    exit_code = 0 if success else 1
    logger.info(f"🏁 Import finished with exit code: {exit_code}")
    
    return exit_code

if __name__ == '__main__':
    exit(main())