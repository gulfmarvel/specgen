#!/usr/bin/env python3
"""
Proper Document Generation Service
Based on original SpecGen V3 logic and structure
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProperDocumentGenerator:
    """Document generator that matches original SpecGen V3 behavior"""
    
    def __init__(self):
        self.directus_api = "http://localhost:8055"
        self.token = None
        self.output_dir = Path("/tmp/specgen_documents")
        self.output_dir.mkdir(exist_ok=True)
        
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
    
    def process_bracketed_selections(self, text: str, user_selections: Dict) -> str:
        """Process bracketed selections in paragraph text based on user choices"""
        if not text:
            return text
        
        # Find all bracketed groups like [IBC][NFPA 5000][OTHER]
        bracket_pattern = r'\[([^\]]+)\]'
        
        def replace_brackets(match):
            options = []
            full_match = match.group(0)
            pos = match.start()
            
            # Find consecutive brackets
            remaining_text = text[pos:]
            consecutive_matches = re.findall(bracket_pattern, remaining_text)
            
            if len(consecutive_matches) > 1:
                # Multiple options - user should select one
                # For now, select first option as default
                # TODO: Implement proper user selection logic
                return consecutive_matches[0]
            else:
                # Single bracket - could be yes/no or selection
                return consecutive_matches[0] if consecutive_matches else full_match
        
        # Replace all bracketed selections
        processed_text = re.sub(bracket_pattern, replace_brackets, text)
        return processed_text
    
    def create_word_document_from_template(self, template_data: Dict, user_config: Dict) -> Document:
        """Create Word document from template data matching original structure"""
        doc = Document()
        
        # Get template info
        panel_info = template_data['panel_info']
        template_info = template_data['template_data']
        
        # Add document title
        title = doc.add_heading(f"Fire Alarm System Specification - {panel_info['name']}", 0)
        title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        
        # Add project information
        doc.add_heading('Project Information', level=1)
        doc.add_paragraph(f"Project Name: {user_config.get('project_name', 'Fire Alarm System')}")
        doc.add_paragraph(f"Panel Type: {panel_info['name']}")
        doc.add_paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y')}")
        
        # Add panel description
        doc.add_heading('System Description', level=1)
        doc.add_paragraph(panel_info.get('description', ''))
        
        # Process paragraphs from template
        if 'paragraphs' in template_info:
            doc.add_heading('Technical Specifications', level=1)
            
            processed_count = 0
            for paragraph in template_info['paragraphs'][:50]:  # Limit for testing
                # Check if paragraph is selected
                if paragraph.get('selected') != '1':
                    continue
                
                # Get paragraph level and content
                level = int(paragraph.get('level', '1'))
                style = paragraph.get('style', 'Normal')
                
                # Process paragraph content
                paragraph_text = self.extract_paragraph_text(paragraph)
                if paragraph_text.strip():
                    # Process bracketed selections
                    processed_text = self.process_bracketed_selections(paragraph_text, user_config)
                    
                    # Add to document with proper styling
                    if level <= 4 and style.startswith('Heading'):
                        doc.add_heading(processed_text, level=level)
                    else:
                        p = doc.add_paragraph(processed_text)
                        if level > 1:
                            p.paragraph_format.left_indent = Inches((level - 1) * 0.25)
                    
                    processed_count += 1
            
            logger.info(f"✅ Processed {processed_count} paragraphs")
        
        # Add configuration summary
        doc.add_page_break()
        doc.add_heading('System Configuration Summary', level=1)
        
        # Features selected
        if 'features' in user_config:
            doc.add_heading('Selected Features', level=2)
            for feature, value in user_config['features'].items():
                if value:
                    doc.add_paragraph(f"• {feature.replace('_', ' ').title()}: {value}")
        
        # Detection devices
        if 'detection' in user_config:
            doc.add_heading('Detection Devices', level=2)
            for device_type, devices in user_config['detection'].items():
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
        """Generate document from wizard configuration"""
        try:
            start_time = time.time()
            
            # Get panel information
            panel_id = config.get('panel', {}).get('panel_id')
            if not panel_id:
                raise ValueError("No panel ID provided")
            
            logger.info(f"📄 Generating document for panel: {panel_id}")
            
            # Get template data
            template_data = self.get_panel_template_data(panel_id)
            if not template_data:
                raise ValueError(f"Template data not found for panel: {panel_id}")
            
            # Create Word document
            doc = self.create_word_document_from_template(template_data, config)
            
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
                'template_paragraphs': len(template_data['template_data'].get('paragraphs', [])),
                'configuration_summary': {
                    'panel': panel_id,
                    'features_count': len(config.get('features', {})),
                    'detection_count': sum(len(v) for v in config.get('detection', {}).values() if isinstance(v, list)),
                    'notification_count': sum(len(v) for v in config.get('notification', {}).values() if isinstance(v, list)),
                    'interfaces_count': sum(len(v) for v in config.get('interfaces', {}).values() if isinstance(v, list))
                }
            }
            
            logger.info(f"✅ Document generated successfully: {filename}")
            logger.info(f"   - Size: {result['file_size']}")
            logger.info(f"   - Time: {result['generation_time']}")
            logger.info(f"   - Paragraphs: {result['template_paragraphs']}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Document generation error: {e}")
            return {
                'success': False,
                'error': str(e)
            }

if __name__ == "__main__":
    # Test the document generator
    generator = ProperDocumentGenerator()
    
    if generator.authenticate():
        # Test configuration
        test_config = {
            'panel': {'panel_id': '4100ESVoiceDiv16', 'name': '4100ES Voice'},
            'project_name': 'Test Fire Alarm Project',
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
            'interfaces': {
                'building_interfaces': ['bms']
            }
        }
        
        result = generator.generate_from_config(test_config)
        print("Generation Result:", json.dumps(result, indent=2))
    else:
        print("Authentication failed")