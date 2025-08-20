#!/usr/bin/env python3
"""
Simple XML test to see the actual structure
"""

from pathlib import Path
import re

xml_file = Path('/root/specificationGen/Locales/USA NFPA English DIV16/4100ESSuppressionDiv16.xml')

# Read the file
with open(xml_file, 'r', encoding='utf-16le', errors='ignore') as f:
    content = f.read()

print(f"File size: {len(content)} characters")

# Find actual XML content (skip DOCTYPE)
# Look for the opening Document tag
doc_start = content.find('<Document')
if doc_start > 0:
    print(f"Document element starts at position: {doc_start}")
    
    # Extract just the Document part
    doc_end = content.rfind('</Document>') + len('</Document>')
    if doc_end > doc_start:
        xml_content = content[doc_start:doc_end]
        print(f"Document XML length: {len(xml_content)}")
        print(f"First 500 chars of Document: {xml_content[:500]}")
        
        # Try to parse just this part
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_content)
            print(f"Successfully parsed! Root tag: {root.tag}")
            print(f"Root has {len(root)} children")
            
            # Find DocumentBody
            doc_body = root.find('DocumentBody')
            if doc_body is not None:
                print(f"DocumentBody found with {len(doc_body)} children")
                
                # Look for paragraph-like content
                all_elements = []
                def collect_elements(element, depth=0):
                    if element.text and element.text.strip() and len(element.text.strip()) > 20:
                        all_elements.append((depth, element.tag, element.text.strip()[:100]))
                    for child in element:
                        collect_elements(child, depth + 1)
                
                collect_elements(doc_body)
                print(f"Found {len(all_elements)} text elements")
                
                # Show first few
                for i, (depth, tag, text) in enumerate(all_elements[:5]):
                    print(f"  {i+1}. Depth {depth}, Tag: {tag}, Text: {text}")
            
        except Exception as e:
            print(f"Parse error: {e}")
else:
    print("No Document element found!")