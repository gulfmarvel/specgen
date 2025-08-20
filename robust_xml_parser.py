#!/usr/bin/env python3
"""
Robust UTF-16 XML Parser for SpecGen V3
Handles all encoding issues, validation, and error recovery
"""

import xml.etree.ElementTree as ET
import chardet
import logging
from pathlib import Path
from typing import Optional, Dict, List, Any, Tuple
import json
import re

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SpecGenXMLParseError(Exception):
    """Custom exception for SpecGen XML parsing errors"""
    pass

class RobustXMLParser:
    """Robust XML parser with comprehensive error handling"""
    
    def __init__(self):
        self.encoding_attempts = [
            'utf-16le',  # Most common for SpecGen files
            'utf-16be',  # Alternative UTF-16 encoding
            'utf-16',    # Auto-detect UTF-16
            'utf-8',     # Fallback
            'cp1252',    # Windows encoding fallback
            'iso-8859-1' # Final fallback
        ]
    
    def detect_encoding(self, file_path: Path) -> str:
        """Detect file encoding using multiple methods"""
        try:
            # Method 1: Check for BOM
            with open(file_path, 'rb') as f:
                bom = f.read(4)
                
            if bom.startswith(b'\xff\xfe\x00\x00'):
                return 'utf-32le'
            elif bom.startswith(b'\x00\x00\xfe\xff'):
                return 'utf-32be'
            elif bom.startswith(b'\xff\xfe'):
                return 'utf-16le'
            elif bom.startswith(b'\xfe\xff'):
                return 'utf-16be'
            elif bom.startswith(b'\xef\xbb\xbf'):
                return 'utf-8-sig'
            
            # Method 2: Use chardet library
            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)  # Read first 10KB
                
            detected = chardet.detect(raw_data)
            if detected['confidence'] > 0.8:
                logger.info(f"Detected encoding: {detected['encoding']} (confidence: {detected['confidence']})")
                return detected['encoding']
            
            # Method 3: Check XML declaration
            try:
                with open(file_path, 'rb') as f:
                    first_line = f.readline().decode('utf-8', errors='ignore')
                    encoding_match = re.search(r'encoding=["\'](.*?)["\']', first_line)
                    if encoding_match:
                        return encoding_match.group(1)
            except Exception:
                pass
                
            logger.warning(f"Could not detect encoding for {file_path}, will try multiple encodings")
            return 'unknown'
            
        except Exception as e:
            logger.error(f"Error detecting encoding for {file_path}: {e}")
            return 'unknown'
    
    def read_file_with_encoding(self, file_path: Path, encoding: str) -> str:
        """Read file with specific encoding and clean content"""
        try:
            with open(file_path, 'rb') as f:
                raw_data = f.read()
            
            # Remove BOM if present
            if encoding.startswith('utf-16') and raw_data.startswith((b'\xff\xfe', b'\xfe\xff')):
                raw_data = raw_data[2:]
            elif encoding == 'utf-8-sig' and raw_data.startswith(b'\xef\xbb\xbf'):
                raw_data = raw_data[3:]
            
            # Decode the content
            content = raw_data.decode(encoding, errors='replace')
            
            # Clean content
            content = self.clean_xml_content(content)
            
            return content
            
        except Exception as e:
            logger.error(f"Error reading {file_path} with encoding {encoding}: {e}")
            raise
    
    def clean_xml_content(self, content: str) -> str:
        """Clean XML content for parsing"""
        # Remove null bytes
        content = content.replace('\x00', '')
        
        # Remove or replace problematic characters
        content = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', content)
        
        # Fix common XML issues
        content = content.replace('&', '&amp;')
        content = content.replace('&amp;amp;', '&amp;')  # Fix double encoding
        
        # Remove DOCTYPE declarations that cause issues
        content = re.sub(r'<!DOCTYPE[^>]*>', '', content, flags=re.DOTALL)
        content = re.sub(r'<!--[^>]*-->', '', content, flags=re.DOTALL)
        
        # Extract only the main XML document
        doc_start = content.find('<Document')
        if doc_start == -1:
            doc_start = content.find('<SpecGen')
        if doc_start == -1:
            doc_start = content.find('<Navigator')
        
        if doc_start > 0:
            content = content[doc_start:]
        
        return content.strip()
    
    def parse_xml_file(self, file_path: Path) -> Optional[ET.Element]:
        """Parse XML file with comprehensive error handling"""
        logger.info(f"Parsing XML file: {file_path}")
        
        # Detect encoding
        detected_encoding = self.detect_encoding(file_path)
        
        # Try detected encoding first, then fallbacks
        encodings_to_try = []
        if detected_encoding != 'unknown':
            encodings_to_try.append(detected_encoding)
        encodings_to_try.extend([enc for enc in self.encoding_attempts if enc != detected_encoding])
        
        last_error = None
        
        for encoding in encodings_to_try:
            try:
                logger.info(f"Trying encoding: {encoding}")
                
                # Read and clean content
                content = self.read_file_with_encoding(file_path, encoding)
                
                # Validate XML structure
                if not self.validate_xml_structure(content):
                    logger.warning(f"Invalid XML structure with encoding {encoding}")
                    continue
                
                # Parse XML
                root = ET.fromstring(content)
                logger.info(f"Successfully parsed {file_path} with encoding: {encoding}")
                return root
                
            except UnicodeDecodeError as e:
                last_error = e
                logger.warning(f"Unicode decode error with {encoding}: {e}")
                continue
                
            except ET.ParseError as e:
                last_error = e
                logger.warning(f"XML parse error with {encoding}: {e}")
                continue
                
            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error with {encoding}: {e}")
                continue
        
        # If all encodings failed, raise the last error
        error_msg = f"Failed to parse {file_path} with any encoding. Last error: {last_error}"
        logger.error(error_msg)
        raise SpecGenXMLParseError(error_msg)
    
    def validate_xml_structure(self, content: str) -> bool:
        """Validate basic XML structure"""
        try:
            # Check for basic XML structure
            if not content.strip().startswith('<'):
                return False
            
            # Check for balanced tags (basic validation)
            open_tags = len(re.findall(r'<[^/!][^>]*[^/]>', content))
            close_tags = len(re.findall(r'</[^>]+>', content))
            self_closing = len(re.findall(r'<[^>]+/>', content))
            
            # Allow some tolerance for validation
            if abs(open_tags - close_tags) <= 2:  # Allow small discrepancy
                return True
            
            logger.warning(f"Tag mismatch: {open_tags} open, {close_tags} close, {self_closing} self-closing")
            return False
            
        except Exception as e:
            logger.error(f"Error validating XML structure: {e}")
            return False
    
    def parse_with_recovery(self, file_path: Path) -> Tuple[Optional[ET.Element], List[str]]:
        """Parse XML with error recovery and detailed error reporting"""
        errors = []
        
        try:
            root = self.parse_xml_file(file_path)
            return root, errors
            
        except SpecGenXMLParseError as e:
            errors.append(str(e))
            
            # Attempt recovery strategies
            logger.info("Attempting XML recovery strategies...")
            
            try:
                # Recovery strategy 1: Try to fix common issues
                content = self.read_file_with_encoding(file_path, 'utf-16le')
                content = self.fix_common_xml_issues(content)
                
                root = ET.fromstring(content)
                errors.append("Recovered using common fixes")
                return root, errors
                
            except Exception as recovery_error:
                errors.append(f"Recovery attempt failed: {recovery_error}")
        
        return None, errors
    
    def fix_common_xml_issues(self, content: str) -> str:
        """Fix common XML parsing issues"""
        # Fix unclosed tags
        content = re.sub(r'<([^/>]+)>([^<]*)</\1>', r'<\1>\2</\1>', content)
        
        # Fix attribute issues
        content = re.sub(r'(\w+)=([^"\s>]+)', r'\1="\2"', content)
        
        # Escape unescaped ampersands
        content = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;)', '&amp;', content)
        
        return content

def main():
    """Test the robust XML parser"""
    parser = RobustXMLParser()
    
    # Test with SpecGen files
    specgen_dir = Path('/root/specificationGen')
    test_files = [
        specgen_dir / '4100ES Specs.sg3Doc',
        specgen_dir / 'Locales' / 'USA NFPA English DIV16' / 'SpecGen.xml',
        specgen_dir / 'Locales' / 'USA NFPA English DIV16' / 'Navigation.xml'
    ]
    
    results = {}
    
    for test_file in test_files:
        if test_file.exists():
            logger.info(f"\n{'='*60}")
            logger.info(f"Testing: {test_file}")
            logger.info(f"{'='*60}")
            
            try:
                root, errors = parser.parse_with_recovery(test_file)
                
                if root is not None:
                    results[str(test_file)] = {
                        'status': 'success',
                        'root_tag': root.tag,
                        'children_count': len(list(root)),
                        'errors': errors
                    }
                    logger.info(f"✅ SUCCESS: Root tag: {root.tag}, Children: {len(list(root))}")
                else:
                    results[str(test_file)] = {
                        'status': 'failed',
                        'errors': errors
                    }
                    logger.error(f"❌ FAILED: {errors}")
                    
            except Exception as e:
                results[str(test_file)] = {
                    'status': 'error',
                    'errors': [str(e)]
                }
                logger.error(f"💥 ERROR: {e}")
        else:
            logger.warning(f"File not found: {test_file}")
    
    # Save results
    with open('/root/specgen/xml_parsing_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"\n📊 PARSING TEST RESULTS:")
    for file_path, result in results.items():
        status_icon = "✅" if result['status'] == 'success' else "❌" if result['status'] == 'failed' else "💥"
        logger.info(f"{status_icon} {Path(file_path).name}: {result['status']}")
    
    return results

if __name__ == '__main__':
    main()