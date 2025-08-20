#!/usr/bin/env python3
"""
File Storage Configuration for SpecGen
Proper file handling, naming, and storage to avoid path issues
"""

import os
import hashlib
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
import uuid
import mimetypes
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FileStorageManager:
    """Manages file storage with proper naming and organization"""
    
    def __init__(self, base_storage_path: str = "/root/specgen/storage"):
        self.base_path = Path(base_storage_path)
        self.allowed_extensions = {
            'images': {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'},
            'documents': {'.pdf', '.doc', '.docx', '.rtf', '.txt'},
            'templates': {'.dot', '.dotx', '.docx'},
            'archives': {'.zip', '.rar', '.tar', '.gz'},
            'data': {'.xml', '.json', '.csv', '.xlsx'}
        }
        self.max_file_size = {
            'images': 50 * 1024 * 1024,      # 50MB for images
            'documents': 100 * 1024 * 1024,  # 100MB for documents
            'templates': 50 * 1024 * 1024,   # 50MB for templates
            'archives': 500 * 1024 * 1024,   # 500MB for archives
            'data': 10 * 1024 * 1024         # 10MB for data files
        }
        
    def setup_storage_structure(self) -> Dict[str, str]:
        """Create organized storage directory structure"""
        
        directories = {
            'images': self.base_path / 'images',
            'documents': self.base_path / 'documents',
            'templates': self.base_path / 'templates',
            'uploads': self.base_path / 'uploads',
            'cache': self.base_path / 'cache',
            'temp': self.base_path / 'temp',
            'backups': self.base_path / 'backups'
        }
        
        # Create subdirectories for images
        image_subdirs = {
            'panels': directories['images'] / 'panels',
            'products': directories['images'] / 'products',
            'diagrams': directories['images'] / 'diagrams',
            'thumbnails': directories['images'] / 'thumbnails'
        }
        
        # Create subdirectories for documents
        doc_subdirs = {
            'datasheets': directories['documents'] / 'datasheets',
            'specifications': directories['documents'] / 'specifications',
            'manuals': directories['documents'] / 'manuals',
            'generated': directories['documents'] / 'generated'
        }
        
        # Create all directories
        all_dirs = {**directories, **image_subdirs, **doc_subdirs}
        
        created_paths = {}
        for name, path in all_dirs.items():
            try:
                path.mkdir(parents=True, exist_ok=True)
                # Set proper permissions
                os.chmod(path, 0o755)
                created_paths[name] = str(path)
                logger.info(f"Created directory: {path}")
            except Exception as e:
                logger.error(f"Failed to create directory {path}: {e}")
                
        return created_paths
    
    def generate_safe_filename(self, original_name: str, file_type: str = 'general') -> str:
        """Generate safe, unique filename avoiding path issues"""
        
        # Extract extension
        name_part = Path(original_name).stem
        extension = Path(original_name).suffix.lower()
        
        # Sanitize filename
        safe_name = self.sanitize_filename(name_part)
        
        # Generate unique identifier
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        
        # Create safe filename
        safe_filename = f"{safe_name}_{timestamp}_{unique_id}{extension}"
        
        # Ensure filename length is reasonable
        if len(safe_filename) > 255:
            # Truncate name part but keep timestamp and ID
            max_name_length = 255 - len(f"_{timestamp}_{unique_id}{extension}")
            safe_name = safe_name[:max_name_length]
            safe_filename = f"{safe_name}_{timestamp}_{unique_id}{extension}"
        
        return safe_filename
    
    def sanitize_filename(self, filename: str) -> str:
        """Sanitize filename to avoid path traversal and special characters"""
        
        # Remove path separators
        filename = filename.replace('/', '_').replace('\\', '_')
        
        # Remove or replace problematic characters
        problematic_chars = '<>:"|?*'
        for char in problematic_chars:
            filename = filename.replace(char, '_')
        
        # Replace spaces and multiple underscores
        filename = filename.replace(' ', '_')
        filename = '_'.join(filter(None, filename.split('_')))  # Remove empty parts
        
        # Ensure filename doesn't start with dot or dash
        if filename.startswith('.') or filename.startswith('-'):
            filename = 'file_' + filename
        
        # Limit length
        if len(filename) > 200:
            filename = filename[:200]
            
        return filename
    
    def validate_file(self, file_path: Path, file_type: str = 'general') -> Tuple[bool, List[str]]:
        """Validate file type, size, and content"""
        
        errors = []
        
        if not file_path.exists():
            errors.append(f"File does not exist: {file_path}")
            return False, errors
        
        # Check file size
        file_size = file_path.stat().st_size
        max_size = self.max_file_size.get(file_type, 10 * 1024 * 1024)  # Default 10MB
        
        if file_size > max_size:
            errors.append(f"File too large: {file_size} bytes (max: {max_size})")
        
        # Check file extension
        extension = file_path.suffix.lower()
        allowed_exts = self.allowed_extensions.get(file_type, set())
        
        if allowed_exts and extension not in allowed_exts:
            errors.append(f"Invalid file extension: {extension} (allowed: {allowed_exts})")
        
        # Check MIME type
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            logger.warning(f"Could not determine MIME type for: {file_path}")
        
        # Additional validation for images
        if file_type == 'images' and extension in {'.jpg', '.jpeg', '.png', '.gif'}:
            try:
                # Basic image validation (check if file is actually an image)
                with open(file_path, 'rb') as f:
                    header = f.read(10)
                
                # Check image headers
                image_signatures = {
                    b'\xff\xd8\xff': 'JPEG',
                    b'\x89PNG\r\n\x1a\n': 'PNG', 
                    b'GIF87a': 'GIF',
                    b'GIF89a': 'GIF'
                }
                
                is_valid_image = any(header.startswith(sig) for sig in image_signatures.keys())
                if not is_valid_image:
                    errors.append(f"File does not appear to be a valid image: {file_path}")
                    
            except Exception as e:
                errors.append(f"Error validating image: {e}")
        
        return len(errors) == 0, errors
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file for deduplication"""
        
        hash_sha256 = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_sha256.update(chunk)
            return hash_sha256.hexdigest()
        except Exception as e:
            logger.error(f"Error calculating hash for {file_path}: {e}")
            return ""
    
    def store_file(self, source_path: Path, destination_dir: str, file_type: str = 'general') -> Dict[str, Any]:
        """Store file with proper validation and organization"""
        
        result = {
            'success': False,
            'file_path': None,
            'file_info': {},
            'errors': []
        }
        
        try:
            # Validate source file
            is_valid, validation_errors = self.validate_file(source_path, file_type)
            if not is_valid:
                result['errors'] = validation_errors
                return result
            
            # Generate safe filename
            safe_filename = self.generate_safe_filename(source_path.name, file_type)
            
            # Determine destination path
            dest_dir = self.base_path / destination_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_path = dest_dir / safe_filename
            
            # Check for duplicates using hash
            file_hash = self.calculate_file_hash(source_path)
            existing_file = self.find_duplicate_by_hash(file_hash, dest_dir)
            
            if existing_file:
                logger.info(f"Duplicate file found, using existing: {existing_file}")
                result.update({
                    'success': True,
                    'file_path': str(existing_file),
                    'file_info': self.get_file_info(existing_file),
                    'duplicate': True
                })
                return result
            
            # Copy file to destination
            import shutil
            shutil.copy2(source_path, dest_path)
            
            # Set proper permissions
            os.chmod(dest_path, 0o644)
            
            # Generate file info
            file_info = self.get_file_info(dest_path)
            file_info['hash'] = file_hash
            
            result.update({
                'success': True,
                'file_path': str(dest_path),
                'file_info': file_info,
                'duplicate': False
            })
            
            logger.info(f"File stored successfully: {dest_path}")
            
        except Exception as e:
            result['errors'].append(f"Error storing file: {e}")
            logger.error(f"Error storing file {source_path}: {e}")
        
        return result
    
    def find_duplicate_by_hash(self, file_hash: str, search_dir: Path) -> Optional[Path]:
        """Find existing file with same hash"""
        
        if not file_hash:
            return None
            
        try:
            for file_path in search_dir.rglob('*'):
                if file_path.is_file():
                    existing_hash = self.calculate_file_hash(file_path)
                    if existing_hash == file_hash:
                        return file_path
        except Exception as e:
            logger.error(f"Error searching for duplicates: {e}")
        
        return None
    
    def get_file_info(self, file_path: Path) -> Dict[str, Any]:
        """Get comprehensive file information"""
        
        try:
            stat = file_path.stat()
            mime_type, _ = mimetypes.guess_type(str(file_path))
            
            return {
                'filename': file_path.name,
                'size': stat.st_size,
                'size_human': self.format_file_size(stat.st_size),
                'extension': file_path.suffix.lower(),
                'mime_type': mime_type,
                'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'permissions': oct(stat.st_mode)[-3:]
            }
        except Exception as e:
            logger.error(f"Error getting file info for {file_path}: {e}")
            return {}
    
    def format_file_size(self, size_bytes: int) -> str:
        """Format file size in human readable format"""
        
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} TB"
    
    def cleanup_temp_files(self, max_age_hours: int = 24) -> int:
        """Clean up temporary files older than specified hours"""
        
        temp_dir = self.base_path / 'temp'
        if not temp_dir.exists():
            return 0
        
        import time
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        cleaned_count = 0
        
        try:
            for file_path in temp_dir.rglob('*'):
                if file_path.is_file():
                    file_age = current_time - file_path.stat().st_mtime
                    if file_age > max_age_seconds:
                        file_path.unlink()
                        cleaned_count += 1
                        logger.info(f"Cleaned temp file: {file_path}")
        except Exception as e:
            logger.error(f"Error cleaning temp files: {e}")
        
        return cleaned_count
    
    def generate_config(self) -> Dict[str, Any]:
        """Generate file storage configuration"""
        
        # Convert sets to lists for JSON serialization
        allowed_extensions_json = {}
        for key, value in self.allowed_extensions.items():
            allowed_extensions_json[key] = list(value)
        
        return {
            'storage_paths': {
                'base': str(self.base_path),
                'images': str(self.base_path / 'images'),
                'documents': str(self.base_path / 'documents'),
                'templates': str(self.base_path / 'templates'),
                'uploads': str(self.base_path / 'uploads'),
                'cache': str(self.base_path / 'cache'),
                'temp': str(self.base_path / 'temp')
            },
            'allowed_extensions': allowed_extensions_json,
            'max_file_sizes': self.max_file_size,
            'cleanup_settings': {
                'temp_file_retention_hours': 24,
                'cache_retention_days': 7,
                'backup_retention_days': 30
            },
            'security_settings': {
                'validate_mime_types': True,
                'check_file_signatures': True,
                'prevent_path_traversal': True,
                'max_filename_length': 255
            }
        }

def main():
    """Setup file storage configuration"""
    logger.info("🗂️  CONFIGURING FILE STORAGE SYSTEM")
    logger.info("="*60)
    
    storage_manager = FileStorageManager()
    
    # Setup storage structure
    created_paths = storage_manager.setup_storage_structure()
    
    logger.info(f"\n📁 Created {len(created_paths)} storage directories:")
    for name, path in created_paths.items():
        logger.info(f"   {name}: {path}")
    
    # Generate configuration
    config = storage_manager.generate_config()
    
    # Save configuration
    config_path = '/root/specgen/configs/file_storage_config.json'
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=2)
    
    logger.info(f"\n💾 Configuration saved: {config_path}")
    
    # Test with sample files from SpecGen directory
    specgen_images = Path('/root/specificationGen/Locales/USA NFPA English DIV16/Images')
    if specgen_images.exists():
        sample_images = list(specgen_images.glob('*.jpg'))[:3]  # Test with 3 images
        
        logger.info(f"\n🧪 Testing with {len(sample_images)} sample images:")
        for img_path in sample_images:
            result = storage_manager.store_file(img_path, 'images/panels', 'images')
            status = "✅ SUCCESS" if result['success'] else "❌ FAILED"
            logger.info(f"   {status}: {img_path.name}")
            if result['errors']:
                for error in result['errors']:
                    logger.error(f"     Error: {error}")
    
    logger.info(f"\n🎯 File Storage System Ready!")
    logger.info("   - Organized directory structure")
    logger.info("   - Safe filename generation")
    logger.info("   - File validation and deduplication")
    logger.info("   - Proper permissions and security")
    
    return config_path

if __name__ == '__main__':
    main()