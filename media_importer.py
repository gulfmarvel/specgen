#!/usr/bin/env python3
"""
Media and Template Importer for SpecGen
Process images, PDFs, and Word templates with comprehensive validation
"""

import os
import sys
import json
import logging
import requests
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import time
import hashlib
from datetime import datetime
from PIL import Image
import magic
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class MediaAsset:
    """Media asset data structure"""
    filename: str
    original_name: str
    file_type: str
    file_size: int
    mime_type: str
    storage_path: str
    panel_id: Optional[str] = None
    asset_type: str = "general"
    metadata: Dict[str, Any] = None

class MediaImporter:
    """Import and process media assets for SpecGen"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        
        # File paths
        self.specgen_images = Path("/root/specificationGen/Locales/USA NFPA English DIV16/Images")
        self.specgen_templates = Path("/root/specificationGen/Locales/USA NFPA English DIV16")
        self.storage_base = Path("/root/specgen/storage")
        self.images_storage = self.storage_base / "images" / "panels"
        self.templates_storage = self.storage_base / "templates"
        
        # Ensure storage directories exist
        self.images_storage.mkdir(parents=True, exist_ok=True)
        self.templates_storage.mkdir(parents=True, exist_ok=True)
        
        # Statistics
        self.stats = {
            'images_processed': 0,
            'images_imported': 0,
            'images_failed': 0,
            'templates_processed': 0,
            'templates_imported': 0,
            'templates_failed': 0,
            'total_size_processed': 0,
            'errors': []
        }
        
        # Panel ID mapping (from previous import)
        self.panel_mapping = {}
        
    def authenticate(self) -> bool:
        """Authenticate with Directus"""
        try:
            auth_data = {
                "email": self.email,
                "password": self.password
            }
            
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
        """Load panel ID to UUID mapping from Directus"""
        try:
            response = self.session.get(f"{self.base_url}/items/panels?fields=id,panel_id,name")
            if response.status_code == 200:
                panels = response.json()['data']
                for panel in panels:
                    self.panel_mapping[panel['panel_id']] = {
                        'uuid': panel['id'],
                        'name': panel['name']
                    }
                logger.info(f"✅ Loaded mapping for {len(self.panel_mapping)} panels")
                return True
            else:
                logger.error(f"❌ Failed to load panel mapping: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Error loading panel mapping: {e}")
            return False
    
    def analyze_image_file(self, image_path: Path) -> Optional[MediaAsset]:
        """Analyze image file and extract metadata"""
        try:
            # Basic file info
            file_size = image_path.stat().st_size
            original_name = image_path.name
            
            # Detect MIME type
            mime_type = magic.from_file(str(image_path), mime=True)
            
            # Determine file type
            file_type = "image"
            if mime_type.startswith("image/"):
                file_type = "image"
            
            # Try to open with PIL for detailed analysis
            metadata = {}
            try:
                with Image.open(image_path) as img:
                    metadata.update({
                        'width': img.width,
                        'height': img.height,
                        'format': img.format,
                        'mode': img.mode,
                        'has_transparency': img.mode in ('RGBA', 'LA') or 'transparency' in img.info
                    })
                    
                    # Calculate aspect ratio
                    if img.height > 0:
                        metadata['aspect_ratio'] = round(img.width / img.height, 2)
                    
                    # Determine if it's a thumbnail size
                    metadata['is_thumbnail'] = img.width <= 150 or img.height <= 150
                    
                    # Analyze file for panel association
                    panel_id = self.determine_panel_from_filename(image_path.stem)
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not analyze image details for {image_path}: {e}")
            
            # Generate safe filename
            safe_filename = self.generate_safe_filename(original_name)
            storage_path = str(self.images_storage / safe_filename)
            
            # Determine asset type
            asset_type = self.determine_asset_type(image_path.stem)
            
            media_asset = MediaAsset(
                filename=safe_filename,
                original_name=original_name,
                file_type=file_type,
                file_size=file_size,
                mime_type=mime_type,
                storage_path=storage_path,
                panel_id=panel_id,
                asset_type=asset_type,
                metadata=metadata
            )
            
            return media_asset
            
        except Exception as e:
            logger.error(f"❌ Error analyzing image {image_path}: {e}")
            return None
    
    def determine_panel_from_filename(self, filename_stem: str) -> Optional[str]:
        """Determine which panel this image belongs to based on filename"""
        filename_lower = filename_stem.lower()
        
        # Direct matches
        if filename_stem in self.panel_mapping:
            return filename_stem
        
        # Try variations
        variations = [
            filename_stem,
            filename_stem.replace('_', ''),
            filename_stem.replace('-', ''),
            filename_stem + 'Div16',
            filename_stem.replace('Div16', ''),
        ]
        
        for variation in variations:
            if variation in self.panel_mapping:
                return variation
        
        # Partial matches
        for panel_id in self.panel_mapping.keys():
            panel_lower = panel_id.lower()
            if (filename_lower in panel_lower or 
                panel_lower in filename_lower or
                filename_lower.replace('_', '') in panel_lower.replace('_', '')):
                return panel_id
        
        return None
    
    def determine_asset_type(self, filename_stem: str) -> str:
        """Determine the type of asset based on filename"""
        filename_lower = filename_stem.lower()
        
        if any(term in filename_lower for term in ['suppression', 'suppress']):
            return 'panel_suppression'
        elif any(term in filename_lower for term in ['network', 'net']):
            return 'panel_network'
        elif any(term in filename_lower for term in ['voice', 'audio']):
            return 'panel_voice'
        elif any(term in filename_lower for term in ['addr', 'addressable']):
            return 'panel_addressable'
        elif any(term in filename_lower for term in ['basic', 'standard']):
            return 'panel_basic'
        elif any(term in filename_lower for term in ['hybrid']):
            return 'panel_hybrid'
        elif any(term in filename_lower for term in ['detector', 'smoke', 'heat']):
            return 'device_image'
        elif any(term in filename_lower for term in ['building', 'bldg']):
            return 'application_diagram'
        elif filename_lower in ['default', 'splash', 'logo', 'icon']:
            return 'system_image'
        else:
            return 'panel_image'
    
    def generate_safe_filename(self, original_name: str) -> str:
        """Generate safe filename with timestamp"""
        stem = Path(original_name).stem
        suffix = Path(original_name).suffix
        
        # Clean the stem
        safe_stem = "".join(c for c in stem if c.isalnum() or c in "._-")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        return f"{safe_stem}_{timestamp}{suffix}"
    
    def copy_and_validate_image(self, source: Path, media_asset: MediaAsset) -> bool:
        """Copy image to storage and validate integrity"""
        try:
            # Copy file
            shutil.copy2(source, media_asset.storage_path)
            
            # Validate copy by comparing sizes
            source_size = source.stat().st_size
            dest_size = Path(media_asset.storage_path).stat().st_size
            
            if source_size != dest_size:
                logger.error(f"❌ File copy validation failed: {source} -> {media_asset.storage_path}")
                return False
            
            # Set proper permissions
            os.chmod(media_asset.storage_path, 0o644)
            
            logger.debug(f"✅ Image copied: {source.name} -> {Path(media_asset.storage_path).name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error copying image {source}: {e}")
            return False
    
    def import_media_asset_to_directus(self, media_asset: MediaAsset) -> bool:
        """Import media asset record to Directus"""
        try:
            # Get panel UUID if panel_id is set
            panel_uuid = None
            if media_asset.panel_id and media_asset.panel_id in self.panel_mapping:
                panel_uuid = self.panel_mapping[media_asset.panel_id]['uuid']
            
            media_data = {
                'filename': media_asset.filename,
                'original_name': media_asset.original_name,
                'file_type': media_asset.file_type,
                'file_size': media_asset.file_size,
                'mime_type': media_asset.mime_type,
                'storage_path': media_asset.storage_path,
                'panel_id': panel_uuid,
                'asset_type': media_asset.asset_type,
                'metadata': media_asset.metadata or {}
            }
            
            response = self.session.post(f"{self.base_url}/items/media_assets", json=media_data)
            
            if response.status_code in [200, 201]:
                logger.info(f"   ✅ Media asset imported: {media_asset.filename}")
                return True
            elif response.status_code == 400:
                error_text = response.text.lower()
                if 'duplicate' in error_text or 'already exists' in error_text:
                    logger.warning(f"   ⚠️ Media asset already exists: {media_asset.filename}")
                    return True
            else:
                logger.error(f"   ❌ Failed to import media asset: {response.status_code} - {response.text}")
                return False
            
        except Exception as e:
            logger.error(f"❌ Error importing media asset {media_asset.filename}: {e}")
            return False
    
    def process_template_file(self, template_path: Path) -> Optional[Dict[str, Any]]:
        """Process Word template file"""
        try:
            if not template_path.suffix.lower() in ['.dot', '.dotx', '.docx']:
                return None
            
            file_size = template_path.stat().st_size
            mime_type = magic.from_file(str(template_path), mime=True)
            
            # Copy to storage
            safe_filename = self.generate_safe_filename(template_path.name)
            storage_path = self.templates_storage / safe_filename
            shutil.copy2(template_path, storage_path)
            os.chmod(storage_path, 0o644)
            
            # Analyze template content (basic analysis)
            template_data = {
                'file_info': {
                    'size_bytes': file_size,
                    'mime_type': mime_type,
                    'extension': template_path.suffix.lower()
                },
                'detected_features': [],
                'sections': ['header', 'body', 'footer'],  # Standard sections
                'formatting_rules': {
                    'default_font': 'Arial',
                    'default_size': 11,
                    'line_spacing': 1.15,
                    'margin_inches': 1.0
                }
            }
            
            # Detect features from filename
            filename_lower = template_path.stem.lower()
            if 'master' in filename_lower:
                template_data['detected_features'].append('master_template')
            if 'format' in filename_lower:
                template_data['detected_features'].append('formatting_template')
            
            template_record = {
                'name': template_path.stem.replace('SpecGen', 'SpecGen ').replace('Master', 'Master ').title(),
                'version': '1.0',
                'file_path': str(storage_path),
                'template_data': template_data,
                'is_active': True
            }
            
            return template_record
            
        except Exception as e:
            logger.error(f"❌ Error processing template {template_path}: {e}")
            return None
    
    def import_template_to_directus(self, template_data: Dict[str, Any]) -> bool:
        """Import template record to Directus"""
        try:
            response = self.session.post(f"{self.base_url}/items/templates", json=template_data)
            
            if response.status_code in [200, 201]:
                logger.info(f"   ✅ Template imported: {template_data['name']}")
                return True
            elif response.status_code == 400:
                error_text = response.text.lower()
                if 'duplicate' in error_text or 'already exists' in error_text:
                    logger.warning(f"   ⚠️ Template already exists: {template_data['name']}")
                    return True
            else:
                logger.error(f"   ❌ Failed to import template: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error importing template {template_data['name']}: {e}")
            return False
    
    def process_all_images(self) -> bool:
        """Process all images in the SpecGen images directory"""
        logger.info("🖼️ PROCESSING SPECGEN IMAGES")
        logger.info("="*60)
        
        if not self.specgen_images.exists():
            logger.error(f"❌ Images directory not found: {self.specgen_images}")
            return False
        
        # Get all image files
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'}
        image_files = []
        
        for file_path in self.specgen_images.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in image_extensions:
                image_files.append(file_path)
        
        logger.info(f"📋 Found {len(image_files)} image files to process")
        
        for image_path in sorted(image_files):
            logger.info(f"\n🔍 Processing: {image_path.name}")
            
            try:
                # Analyze image
                media_asset = self.analyze_image_file(image_path)
                if not media_asset:
                    self.stats['images_failed'] += 1
                    continue
                
                # Copy to storage
                if not self.copy_and_validate_image(image_path, media_asset):
                    self.stats['images_failed'] += 1
                    continue
                
                # Import to Directus
                if self.import_media_asset_to_directus(media_asset):
                    self.stats['images_imported'] += 1
                else:
                    self.stats['images_failed'] += 1
                
                self.stats['images_processed'] += 1
                self.stats['total_size_processed'] += media_asset.file_size
                
                # Log details
                panel_name = "No panel association"
                if media_asset.panel_id and media_asset.panel_id in self.panel_mapping:
                    panel_name = self.panel_mapping[media_asset.panel_id]['name']
                
                logger.info(f"   📊 Size: {media_asset.file_size} bytes, Type: {media_asset.asset_type}")
                logger.info(f"   🔗 Panel: {panel_name}")
                
                if media_asset.metadata:
                    dimensions = f"{media_asset.metadata.get('width', 0)}x{media_asset.metadata.get('height', 0)}"
                    logger.info(f"   📐 Dimensions: {dimensions}")
                
            except Exception as e:
                logger.error(f"❌ Error processing {image_path.name}: {e}")
                self.stats['images_failed'] += 1
                self.stats['errors'].append(f"Image processing error: {image_path.name} - {str(e)}")
        
        success_rate = (self.stats['images_imported'] / max(1, self.stats['images_processed'])) * 100
        logger.info(f"\n✅ Image processing complete: {self.stats['images_imported']}/{self.stats['images_processed']} imported ({success_rate:.1f}%)")
        
        return success_rate > 80  # Consider successful if >80% imported
    
    def process_all_templates(self) -> bool:
        """Process all template files"""
        logger.info("\n📄 PROCESSING SPECGEN TEMPLATES")
        logger.info("="*60)
        
        # Get all template files
        template_extensions = {'.dot', '.dotx', '.docx'}
        template_files = []
        
        for file_path in self.specgen_templates.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in template_extensions:
                template_files.append(file_path)
        
        logger.info(f"📋 Found {len(template_files)} template files to process")
        
        for template_path in sorted(template_files):
            logger.info(f"\n🔍 Processing: {template_path.name}")
            
            try:
                # Process template
                template_data = self.process_template_file(template_path)
                if not template_data:
                    self.stats['templates_failed'] += 1
                    continue
                
                # Import to Directus
                if self.import_template_to_directus(template_data):
                    self.stats['templates_imported'] += 1
                else:
                    self.stats['templates_failed'] += 1
                
                self.stats['templates_processed'] += 1
                
                logger.info(f"   📊 Size: {template_path.stat().st_size} bytes")
                logger.info(f"   🎨 Features: {', '.join(template_data['template_data']['detected_features'])}")
                
            except Exception as e:
                logger.error(f"❌ Error processing {template_path.name}: {e}")
                self.stats['templates_failed'] += 1
                self.stats['errors'].append(f"Template processing error: {template_path.name} - {str(e)}")
        
        success_rate = (self.stats['templates_imported'] / max(1, self.stats['templates_processed'])) * 100
        logger.info(f"\n✅ Template processing complete: {self.stats['templates_imported']}/{self.stats['templates_processed']} imported ({success_rate:.1f}%)")
        
        return success_rate > 80
    
    def generate_media_report(self):
        """Generate comprehensive media import report"""
        logger.info("\n" + "="*60)
        logger.info("📊 MEDIA IMPORT REPORT")
        logger.info("="*60)
        
        logger.info(f"🖼️ IMAGES:")
        logger.info(f"   Processed: {self.stats['images_processed']}")
        logger.info(f"   Imported: {self.stats['images_imported']}")
        logger.info(f"   Failed: {self.stats['images_failed']}")
        
        logger.info(f"\n📄 TEMPLATES:")
        logger.info(f"   Processed: {self.stats['templates_processed']}")
        logger.info(f"   Imported: {self.stats['templates_imported']}")
        logger.info(f"   Failed: {self.stats['templates_failed']}")
        
        total_mb = self.stats['total_size_processed'] / (1024 * 1024)
        logger.info(f"\n💾 STORAGE:")
        logger.info(f"   Total processed: {total_mb:.2f} MB")
        logger.info(f"   Images storage: {self.images_storage}")
        logger.info(f"   Templates storage: {self.templates_storage}")
        
        if self.stats['errors']:
            logger.info(f"\n❌ ERRORS ({len(self.stats['errors'])}):")
            for error in self.stats['errors'][-5]:  # Show last 5 errors
                logger.error(f"   - {error}")
        
        # Save detailed report
        report_data = {
            'timestamp': datetime.now().isoformat(),
            'statistics': self.stats,
            'panel_mapping': self.panel_mapping,
            'storage_paths': {
                'images': str(self.images_storage),
                'templates': str(self.templates_storage)
            }
        }
        
        report_file = Path('/root/specgen/media_import_report.json')
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        logger.info(f"\n📄 Detailed report saved: {report_file}")
    
    def run_complete_media_import(self) -> bool:
        """Execute complete media import process"""
        logger.info("🚀 STARTING MEDIA AND TEMPLATE IMPORT")
        logger.info("="*60)
        
        # Step 1: Authenticate
        if not self.authenticate():
            return False
        
        # Step 2: Load panel mapping
        if not self.load_panel_mapping():
            return False
        
        # Step 3: Process images
        images_success = self.process_all_images()
        
        # Step 4: Process templates
        templates_success = self.process_all_templates()
        
        # Step 5: Generate report
        self.generate_media_report()
        
        overall_success = images_success and templates_success
        logger.info(f"\n{'✅' if overall_success else '⚠️'} MEDIA IMPORT {'COMPLETE' if overall_success else 'COMPLETED WITH ISSUES'}")
        
        return overall_success

def main():
    """Main media import execution"""
    importer = MediaImporter()
    success = importer.run_complete_media_import()
    
    return 0 if success else 1

if __name__ == '__main__':
    exit(main())