#!/usr/bin/env python3
"""
Integrated Document Generation Service
Handles wizard configurations and generates Word documents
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IntegratedDocumentGenerator:
    """Document generator that handles wizard configurations"""
    
    def __init__(self):
        self.directus_api = "http://localhost:8055"
        self.token = None
        self.output_dir = Path("/tmp/specgen_documents")
        self.output_dir.mkdir(exist_ok=True)
    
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
    
    def get_panel_paragraphs(self, panel_id: str) -> List[Dict]:
        """Get paragraphs for a specific panel"""
        try:
            response = requests.get(
                f"{self.directus_api}/items/paragraphs",
                params={
                    "filter[panel_id][_eq]": panel_id,
                    "sort": "paragraph_number",
                    "limit": -1
                },
                headers={"Authorization": f"Bearer {self.token}"}
            )
            
            if response.status_code == 200:
                paragraphs = response.json()['data']
                logger.info(f"✅ Retrieved {len(paragraphs)} paragraphs for panel")
                return paragraphs
            else:
                logger.error(f"❌ Failed to get paragraphs: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"❌ Error getting paragraphs: {e}")
            return []
    
    def filter_paragraphs_by_configuration(self, paragraphs: List[Dict], config: Dict) -> List[Dict]:
        """Filter paragraphs based on wizard configuration"""
        logger.info("🔍 Filtering paragraphs based on configuration...")
        
        filtered_paragraphs = []
        
        # Get configuration selections
        features = config.get('features', {})
        detection = config.get('detection', {})
        notification = config.get('notification', {})
        interfaces = config.get('interfaces', {})
        
        for paragraph in paragraphs:
            content = paragraph.get('content', '').lower()
            include_paragraph = True
            
            # Apply feature-based filtering
            if features.get('audio_type') == 'none':
                if any(word in content for word in ['audio', 'speaker', 'microphone', 'amplifier']):
                    include_paragraph = False
            
            if not features.get('firefighter_phone', False):
                if 'firefighter' in content or 'fire fighter' in content:
                    include_paragraph = False
            
            # Apply detection filtering
            if not detection.get('smoke_detectors'):
                if 'smoke detector' in content and 'smoke' in content:
                    include_paragraph = False
            
            # Apply notification filtering  
            if not notification.get('notification_devices'):
                if any(word in content for word in ['horn', 'strobe', 'speaker']):
                    include_paragraph = False
            
            # Apply interface filtering
            if not interfaces.get('annunciators'):
                if 'annunciator' in content:
                    include_paragraph = False
            
            if not interfaces.get('command_centers'):
                if 'command center' in content or 'graphic' in content:
                    include_paragraph = False
            
            if include_paragraph:
                filtered_paragraphs.append(paragraph)
        
        logger.info(f"✅ Filtered from {len(paragraphs)} to {len(filtered_paragraphs)} paragraphs")
        return filtered_paragraphs
    
    def create_document_from_configuration(self, config: Dict) -> str:
        """Create Word document from wizard configuration"""
        logger.info("📄 Creating Word document from configuration...")
        
        # Create new document
        doc = Document()
        
        # Add title
        title = doc.add_heading('Fire Alarm System Specification', 0)
        title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        
        # Add project info
        panel_info = config.get('panel', {})
        panel_name = panel_info.get('panel_id', 'Unknown Panel')
        
        doc.add_heading(f'Panel: {panel_name}', level=1)
        
        # Add configuration summary
        doc.add_heading('System Configuration', level=1)
        
        # Features section
        features = config.get('features', {})
        if features:
            doc.add_heading('Panel Features', level=2)
            
            if features.get('firefighter_phone'):
                doc.add_paragraph('• Fire Fighter Phone System included', style='List Bullet')
            
            if features.get('city_tie'):
                doc.add_paragraph('• City Tie connection included', style='List Bullet')
            
            audio_type = features.get('audio_type')
            if audio_type and audio_type != 'none':
                doc.add_paragraph(f'• Audio System: {audio_type.title()}', style='List Bullet')
            
            amplifiers = features.get('amplifiers', [])
            if amplifiers:
                amp_text = ', '.join([amp.replace('_', '-').upper() for amp in amplifiers])
                doc.add_paragraph(f'• Amplifiers: {amp_text}', style='List Bullet')
            
            supervision = features.get('supervision', 'constant')
            doc.add_paragraph(f'• Circuit Supervision: {supervision.title()}', style='List Bullet')
        
        # Detection section
        detection = config.get('detection', {})
        if any(detection.values()):
            doc.add_heading('Detection Devices', level=2)
            
            for device_type, devices in detection.items():
                if devices:
                    device_name = device_type.replace('_', ' ').title()
                    device_list = ', '.join([d.replace('_', ' ').title() for d in devices])
                    doc.add_paragraph(f'• {device_name}: {device_list}', style='List Bullet')
        
        # Notification section
        notification = config.get('notification', {})
        if any(notification.values()):
            doc.add_heading('Notification Appliances', level=2)
            
            for notif_type, devices in notification.items():
                if devices:
                    notif_name = notif_type.replace('_', ' ').title()
                    device_list = ', '.join([d.replace('_', ' ').title() for d in devices])
                    doc.add_paragraph(f'• {notif_name}: {device_list}', style='List Bullet')
        
        # Interfaces section
        interfaces = config.get('interfaces', {})
        if any(interfaces.values()):
            doc.add_heading('Interfaces & Peripherals', level=2)
            
            for interface_type, devices in interfaces.items():
                if devices:
                    interface_name = interface_type.replace('_', ' ').title()
                    device_list = ', '.join([d.replace('_', ' ').title() for d in devices])
                    doc.add_paragraph(f'• {interface_name}: {device_list}', style='List Bullet')
        
        # Get and filter paragraphs
        if panel_info.get('id'):
            paragraphs = self.get_panel_paragraphs(panel_info['id'])
            filtered_paragraphs = self.filter_paragraphs_by_configuration(paragraphs, config)
            
            if filtered_paragraphs:
                doc.add_heading('Technical Specifications', level=1)
                
                # Group paragraphs by level
                current_section = None
                for paragraph in filtered_paragraphs[:50]:  # Limit for demo
                    content = paragraph.get('content', '')
                    level = paragraph.get('level', 1)
                    
                    if len(content) > 100:  # Only substantial paragraphs
                        if level <= 2:
                            # Section header
                            doc.add_heading(content[:100], level=level + 1)
                        else:
                            # Regular paragraph
                            doc.add_paragraph(content, style='Normal')
        
        # Save document
        timestamp = int(time.time())
        filename = f"Fire_Alarm_Specification_{panel_name}_{timestamp}.docx"
        filepath = self.output_dir / filename
        
        doc.save(filepath)
        logger.info(f"✅ Document saved: {filepath}")
        
        return str(filepath)
    
    def generate_from_config(self, config: Dict) -> Dict:
        """Main method to generate document from configuration"""
        start_time = time.time()
        
        try:
            # Authenticate
            if not self.authenticate():
                raise Exception("Authentication failed")
            
            # Generate document
            document_path = self.create_document_from_configuration(config)
            
            # Get file size
            file_size = os.path.getsize(document_path)
            file_size_mb = file_size / (1024 * 1024)
            
            generation_time = time.time() - start_time
            
            result = {
                'success': True,
                'document_path': document_path,
                'filename': os.path.basename(document_path),
                'generation_time': f"{generation_time:.1f} seconds",
                'file_size': f"{file_size_mb:.1f} MB",
                'paragraph_count': len(config.get('filtered_paragraphs', [])),
                'configuration_summary': self.get_config_summary(config)
            }
            
            logger.info(f"✅ Document generation complete: {result['filename']}")
            return result
            
        except Exception as e:
            logger.error(f"❌ Document generation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'generation_time': f"{time.time() - start_time:.1f} seconds"
            }
    
    def get_config_summary(self, config: Dict) -> Dict:
        """Get summary of configuration selections"""
        summary = {
            'panel': config.get('panel', {}).get('panel_id', 'Unknown'),
            'features_count': len([v for v in config.get('features', {}).values() if v]),
            'detection_count': sum(len(v) if isinstance(v, list) else (1 if v else 0) 
                                 for v in config.get('detection', {}).values()),
            'notification_count': sum(len(v) if isinstance(v, list) else (1 if v else 0) 
                                    for v in config.get('notification', {}).values()),
            'interfaces_count': sum(len(v) if isinstance(v, list) else (1 if v else 0) 
                                  for v in config.get('interfaces', {}).values())
        }
        return summary

def main():
    """Test the integrated document generator"""
    generator = IntegratedDocumentGenerator()
    
    # Test configuration
    test_config = {
        'panel': {
            'id': '0030c0d2-a834-40e6-97e1-8689b15619ec',
            'panel_id': '4010ESHybridNetworkDiv16',
            'name': '4010ESHybridNetworkDiv16'
        },
        'features': {
            'firefighter_phone': True,
            'audio_type': 'digital',
            'amplifiers': ['100w', 'flex_50'],
            'supervision': 'constant'
        },
        'detection': {
            'smoke_detectors': ['addressable'],
            'manual_devices': ['pull_stations']
        },
        'notification': {
            'nac_type': ['addressable'],
            'notification_devices': ['horn_strobe']
        },
        'interfaces': {
            'command_centers': ['gcc'],
            'building_interfaces': ['bms']
        }
    }
    
    result = generator.generate_from_config(test_config)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()