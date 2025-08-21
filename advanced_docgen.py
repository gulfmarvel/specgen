#!/usr/bin/env python3
"""
Advanced Document Generation Service
Integrates Q1-Q9 question system and bracketed selection processing
"""

import os
import sys
import json
import logging
import requests
from pathlib import Path
from typing import Dict, List, Any, Optional
import time
from datetime import datetime
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
import re

# Import our custom systems
from question_system import QuestionSystem
from bracketed_selection_engine import BracketedSelectionEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedDocumentGenerator:
    """Advanced document generator with Q1-Q9 and bracketed selection processing"""
    
    def __init__(self):
        self.directus_api = "http://localhost:8055"
        self.token = None
        self.output_dir = Path("/tmp/specgen_documents")
        self.output_dir.mkdir(exist_ok=True)
        
        # Initialize systems
        self.question_system = QuestionSystem()
        self.bracket_engine = BracketedSelectionEngine()
        
        # Load comprehensive analysis data
        self.analysis_data = None
        self.load_analysis_data()
    
    def load_analysis_data(self):
        """Load the comprehensive analysis data"""
        try:
            analysis_file = Path("/root/specgen/comprehensive_analysis.json")
            if analysis_file.exists():
                with open(analysis_file, 'r') as f:
                    self.analysis_data = json.load(f)
                logger.info("✅ Loaded comprehensive analysis data")
            else:
                logger.warning("⚠️ Analysis data not found")
        except Exception as e:
            logger.error(f"❌ Error loading analysis data: {e}")
    
    def authenticate(self):
        """Authenticate with Directus"""
        try:
            response = requests.post(f"{self.directus_api}/auth/login", json={
                "email": "admin@example.com",
                "password": "password123"
            })
            
            if response.status_code == 200:
                self.token = response.json()['data']['access_token']
                logger.info("✅ Authenticated with Directus")
                return True
            else:
                logger.error("❌ Authentication failed")
                return False
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def get_panel_template_data(self, panel_id: str) -> Optional[Dict]:
        """Get the template data for a specific panel"""
        if not self.analysis_data:
            return None
            
        # Find panel info first
        panel_info = None
        for panel in self.analysis_data.get('specgen_config', {}).get('panels', []):
            if panel.get('filename') == panel_id:
                panel_info = panel
                break
        
        if not panel_info:
            logger.error(f"❌ Panel not found: {panel_id}")
            return None
        
        # Get template data
        template_data = self.analysis_data.get('templates', {}).get(panel_id)
        if not template_data:
            logger.error(f"❌ Template data not found for: {panel_id}")
            return None
        
        return {
            'panel_info': panel_info,
            'template_data': template_data
        }
    
    def filter_paragraphs_by_questions(self, paragraphs: List[Dict], panel_id: str, question_responses: Dict) -> List[Dict]:
        """Filter paragraphs based on Q1-Q9 question responses"""
        # Get filtering rules from question system
        filtering_rules = self.question_system.process_question_responses(panel_id, question_responses)
        
        logger.info(f"📋 Filtering with {len(filtering_rules['include_tags'])} include tags, {len(filtering_rules['exclude_tags'])} exclude tags")
        
        filtered_paragraphs = []
        
        for paragraph in paragraphs:
            # Check if paragraph should be included
            include = True
            para_text = self.extract_paragraph_text(paragraph)
            
            # Check exclude tags first
            for exclude_tag in filtering_rules['exclude_tags']:
                if exclude_tag in para_text.upper():
                    include = False
                    break
            
            # Check include tags (if any specified)
            if include and filtering_rules['include_tags']:
                has_include_tag = False
                for include_tag in filtering_rules['include_tags']:
                    # Check paragraph text or metadata for tags
                    # This is simplified - in production, you'd have proper tag metadata
                    if self._paragraph_matches_tag(paragraph, include_tag, para_text):
                        has_include_tag = True
                        break
                
                # For now, include paragraphs that match any include tag or have no specific tags
                if has_include_tag or self._is_general_paragraph(paragraph):
                    filtered_paragraphs.append(paragraph)
            elif include:
                # No specific include tags, include if not excluded
                filtered_paragraphs.append(paragraph)
        
        logger.info(f"✅ Filtered: {len(paragraphs)} → {len(filtered_paragraphs)} paragraphs")
        return filtered_paragraphs
    
    def _paragraph_matches_tag(self, paragraph: Dict, tag: str, text: str) -> bool:
        """Check if paragraph matches a specific tag"""
        # Simplified tag matching - in production, paragraphs would have metadata tags
        tag_keywords = {
            'ADDRESSABLE_DETECTION': ['addressable', 'analog', 'idnet', 'slc'],
            'CONVENTIONAL_DETECTION': ['conventional', 'zone', 'non-addressable'],
            'TRUEALARM': ['truealarm', 'true alarm'],
            'TRUEALERT_ADDR': ['truealert', 'addressable notification'],
            'TRUEALERT_CONV': ['truealert', 'conventional notification'],
            'PHOTO_SMOKE': ['photoelectric', 'smoke detector'],
            'HEAT_DETECTION': ['heat detector', 'temperature'],
            'SELF_TEST': ['self-test', 'self test', 'automated test'],
            'PROPOSAL_EVAL': ['proposal', 'evaluation', 'submittal'],
            'ADDR_HORN_STROBE': ['addressable', 'horn', 'strobe'],
            'CONV_HORN_STROBE': ['conventional', 'horn', 'strobe'],
            '75_CANDELA': ['75cd', '75 candela'],
            'ONE_WATT': ['1 watt', '1w'],
            'NETWORK_ANNUNCIATOR': ['network', 'annunciator', 'remote display']
        }
        
        keywords = tag_keywords.get(tag, [tag.lower()])
        text_lower = text.lower()
        
        return any(keyword in text_lower for keyword in keywords)
    
    def _is_general_paragraph(self, paragraph: Dict) -> bool:
        """Check if paragraph is general (not device-specific)"""
        text = self.extract_paragraph_text(paragraph)
        text_lower = text.lower()
        
        # General paragraphs include sections like scope, codes, submittals, etc.
        general_keywords = ['scope', 'code', 'standard', 'submittal', 'warranty', 
                          'qualification', 'delivery', 'storage', 'general', 'requirement']
        
        return any(keyword in text_lower for keyword in general_keywords)
    
    def process_bracketed_selections_in_paragraphs(self, paragraphs: List[Dict], user_selections: Dict) -> List[Dict]:
        """Process all bracketed selections in paragraphs"""
        processed_paragraphs = []
        
        for paragraph in paragraphs:
            para_text = self.extract_paragraph_text(paragraph)
            
            if para_text:
                # Detect bracketed selections
                selections = self.bracket_engine.detect_bracketed_selections(para_text)
                
                if selections:
                    # Process text with user selections
                    processed_text = self.bracket_engine.process_selections(para_text, user_selections)
                    
                    # Create processed paragraph
                    processed_para = paragraph.copy()
                    processed_para['processed_text'] = processed_text
                    processed_para['has_selections'] = True
                    processed_para['selection_count'] = len(selections)
                else:
                    processed_para = paragraph.copy()
                    processed_para['processed_text'] = para_text
                    processed_para['has_selections'] = False
                
                processed_paragraphs.append(processed_para)
            else:
                processed_paragraphs.append(paragraph)
        
        selection_count = sum(1 for p in processed_paragraphs if p.get('has_selections', False))
        logger.info(f"🔧 Processed {selection_count} paragraphs with bracketed selections")
        
        return processed_paragraphs
    
    def create_advanced_word_document(self, template_data: Dict, config: Dict, 
                                    question_responses: Dict, bracket_selections: Dict) -> Document:
        """Create Word document with advanced processing"""
        doc = Document()
        
        # Get template info
        panel_info = template_data['panel_info']
        template_info = template_data['template_data']
        panel_id = panel_info.get('filename')
        
        # Add document title
        title = doc.add_heading(f"Fire Alarm System Specification", 0)
        title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        
        # Add project information
        doc.add_heading('PROJECT INFORMATION', level=1)
        doc.add_paragraph(f"Project Name: {config.get('project_name', 'Fire Alarm System')}")
        doc.add_paragraph(f"Panel Type: {panel_info['name']}")
        doc.add_paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y')}")
        doc.add_paragraph()
        
        # Add question responses summary
        doc.add_heading('SYSTEM CONFIGURATION', level=1)
        doc.add_paragraph("Based on the following selections:")
        
        # List question responses
        questions = self.question_system.get_questions_for_panel(panel_id)
        for question in questions:
            qid = question['id']
            if qid in question_responses:
                response = question_responses[qid]
                if isinstance(response, list):
                    response_text = ', '.join(response)
                else:
                    response_text = str(response)
                doc.add_paragraph(f"• {question['text'][:50]}...: {response_text}", style='List Bullet')
        
        doc.add_page_break()
        
        # Add main specification content
        doc.add_heading('SECTION 16721 - FIRE ALARM SYSTEMS', level=1)
        
        # Get paragraphs from template
        if 'paragraphs' in template_info:
            all_paragraphs = template_info['paragraphs']
            
            # Step 1: Filter paragraphs based on question responses
            filtered_paragraphs = self.filter_paragraphs_by_questions(all_paragraphs, panel_id, question_responses)
            
            # Step 2: Process bracketed selections in remaining paragraphs
            processed_paragraphs = self.process_bracketed_selections_in_paragraphs(filtered_paragraphs, bracket_selections)
            
            # Step 3: Add processed paragraphs to document
            current_section = None
            for paragraph in processed_paragraphs:
                # Skip if not selected
                if paragraph.get('selected') != '1':
                    continue
                
                # Get paragraph content
                para_text = paragraph.get('processed_text', self.extract_paragraph_text(paragraph))
                
                if para_text and para_text.strip():
                    level = int(paragraph.get('level', '1'))
                    style = paragraph.get('style', 'Normal')
                    
                    # Add to document with proper styling
                    if level <= 4 and style.startswith('Heading'):
                        # Track section changes
                        if level == 1:
                            current_section = para_text
                        doc.add_heading(para_text, level=level)
                    else:
                        p = doc.add_paragraph(para_text)
                        if level > 1:
                            p.paragraph_format.left_indent = Inches((level - 1) * 0.25)
            
            logger.info(f"✅ Added {len(processed_paragraphs)} paragraphs to document")
        
        # Add configuration appendix
        doc.add_page_break()
        doc.add_heading('APPENDIX A - CONFIGURATION DETAILS', level=1)
        
        # Features selected
        if 'features' in config:
            doc.add_heading('Panel Features', level=2)
            for feature, value in config['features'].items():
                if value:
                    doc.add_paragraph(f"• {feature.replace('_', ' ').title()}: {value}")
        
        # Detection devices
        if 'detection' in config:
            doc.add_heading('Detection Devices', level=2)
            for device_type, devices in config['detection'].items():
                if devices:
                    doc.add_paragraph(f"• {device_type.replace('_', ' ').title()}: {', '.join(devices)}")
        
        return doc
    
    def extract_paragraph_text(self, paragraph: Dict) -> str:
        """Extract text content from paragraph children"""
        text_parts = []
        
        for child in paragraph.get('children', []):
            if child.get('tag') == 'Text':
                text_parts.append(child.get('text', ''))
        
        return ' '.join(text_parts).strip()
    
    def generate_from_config(self, config: Dict) -> Dict:
        """Generate document from wizard configuration with Q1-Q9 and bracketed selections"""
        try:
            start_time = time.time()
            
            # Get panel information
            panel_id = config.get('panel', {}).get('panel_id')
            if not panel_id:
                raise ValueError("No panel ID provided")
            
            logger.info(f"📄 Generating advanced document for panel: {panel_id}")
            
            # Get template data
            template_data = self.get_panel_template_data(panel_id)
            if not template_data:
                raise ValueError(f"Template data not found for panel: {panel_id}")
            
            # Extract question responses from config
            question_responses = config.get('question_responses', {})
            
            # Extract bracketed selections from config
            bracket_selections = config.get('bracket_selections', {})
            
            # Create Word document with advanced processing
            doc = self.create_advanced_word_document(
                template_data, config, question_responses, bracket_selections
            )
            
            # Generate filename
            timestamp = str(int(time.time()))
            filename = f"Fire_Alarm_Specification_{panel_id}_{timestamp}.docx"
            file_path = self.output_dir / filename
            
            # Save document
            doc.save(str(file_path))
            
            generation_time = time.time() - start_time
            file_size = file_path.stat().st_size
            
            result = {
                'success': True,
                'document_path': str(file_path),
                'filename': filename,
                'generation_time': f"{generation_time:.1f} seconds",
                'file_size': f"{file_size / 1024 / 1024:.1f} MB",
                'panel_id': panel_id,
                'questions_processed': len(question_responses),
                'selections_processed': len(bracket_selections),
                'configuration_summary': {
                    'panel': panel_id,
                    'questions_answered': list(question_responses.keys()),
                    'features_count': len(config.get('features', {})),
                    'detection_count': sum(len(v) for v in config.get('detection', {}).values() if isinstance(v, list)),
                    'notification_count': sum(len(v) for v in config.get('notification', {}).values() if isinstance(v, list))
                }
            }
            
            logger.info(f"✅ Advanced document generated successfully: {filename}")
            logger.info(f"   - Size: {result['file_size']}")
            logger.info(f"   - Time: {result['generation_time']}")
            logger.info(f"   - Questions: {result['questions_processed']}")
            logger.info(f"   - Selections: {result['selections_processed']}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Document generation error: {e}")
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e)
            }

if __name__ == "__main__":
    # Test the advanced document generator
    generator = AdvancedDocumentGenerator()
    
    if generator.authenticate():
        # Test configuration with Q1-Q9 responses and bracketed selections
        test_config = {
            'panel': {'panel_id': '4100ESVoiceDiv16', 'name': '4100ES Voice'},
            'project_name': 'Advanced Test Fire Alarm Project',
            'features': {
                'audio_type': 'digital',
                'firefighter_phone': True,
                'supervision': 'constant'
            },
            'detection': {
                'addressable_detection': ['smoke_detectors', 'heat_detectors'],
                'conventional_detection': ['manual_pull_stations']
            },
            'notification': {
                'nac_type': ['addressable'],
                'notification_devices': ['horns', 'strobes']
            },
            'question_responses': {
                'Q3': ['Photoelectric Smoke Detectors', 'Heat Detectors', 'Multi-Sensor Detectors'],
                'Q4': ['Standard Environment'],
                'Q5': ['Addressable Horn/Strobe Combinations', 'Addressable Speakers'],
                'Q6': 'Yes',
                'Q7': 'Yes',
                'Q8': ['Conventional Horn/Strobe Combinations'],
                'Q9': ['75cd', '110cd', '1 watt']
            },
            'bracket_selections': {
                'sel_100_120': 'IBC',
                'sel_125_150': '2021',
                'sel_200_225': 'NFPA 72',
                'sel_250_275': '120VAC'
            }
        }
        
        result = generator.generate_from_config(test_config)
        print("\nGeneration Result:", json.dumps(result, indent=2))
    else:
        print("Authentication failed")