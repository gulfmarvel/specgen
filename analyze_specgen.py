#!/usr/bin/env python3
"""
SpecGen V3 XML Parser and Analyzer
Analyzes the legacy .sg3Doc files to understand the data structure
"""

import xml.etree.ElementTree as ET
import json
import sys
from pathlib import Path

def parse_utf16_xml(file_path):
    """Parse UTF-16 encoded XML file"""
    try:
        with open(file_path, 'rb') as f:
            content = f.read()
        
        # Remove BOM if present
        if content.startswith(b'\xff\xfe'):
            content = content[2:]
        elif content.startswith(b'\xfe\xff'):
            content = content[2:]
        
        # Decode UTF-16
        xml_string = content.decode('utf-16le')
        
        # Find the start of the actual XML document
        doc_start = xml_string.find('<Document')
        if doc_start == -1:
            doc_start = xml_string.find('<SpecGenAppInfo')
        
        if doc_start > 0:
            xml_string = xml_string[doc_start:]
        
        # Remove null bytes and clean whitespace
        xml_string = xml_string.replace('\x00', '').strip()
        
        # Parse the XML
        root = ET.fromstring(xml_string)
        return root
        
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None

def analyze_document_structure(root):
    """Analyze the document structure"""
    structure = {
        'root_tag': root.tag,
        'properties': {},
        'questions': {},
        'styles': {},
        'body': {}
    }
    
    for child in root:
        if child.tag == 'DocumentProperties':
            structure['properties'] = analyze_properties(child)
        elif child.tag == 'DocumentQuestions':
            structure['questions'] = analyze_questions(child)
        elif child.tag == 'DocumentStyles':
            structure['styles'] = analyze_styles(child)
        elif child.tag == 'DocumentBody':
            structure['body'] = analyze_body(child)
    
    return structure

def analyze_properties(props_element):
    """Analyze document properties"""
    properties = {}
    for prop in props_element:
        properties[prop.tag] = {
            'text': prop.text,
            'attributes': dict(prop.attrib)
        }
    return properties

def analyze_questions(questions_element):
    """Analyze document questions"""
    questions = {}
    question_count = 0
    
    for question in questions_element:
        question_count += 1
        q_data = {
            'attributes': dict(question.attrib),
            'text': question.text,
            'children': []
        }
        
        for child in question:
            q_data['children'].append({
                'tag': child.tag,
                'text': child.text,
                'attributes': dict(child.attrib)
            })
        
        questions[f'Q{question_count}'] = q_data
    
    return questions

def analyze_styles(styles_element):
    """Analyze document styles"""
    styles = {}
    for style in styles_element:
        styles[style.tag] = {
            'text': style.text,
            'attributes': dict(style.attrib)
        }
    return styles

def analyze_body(body_element):
    """Analyze document body"""
    body = {
        'paragraphs': {},
        'total_paragraphs': 0
    }
    
    paragraph_count = 0
    for para in body_element:
        if para.tag == 'Paragraph':
            paragraph_count += 1
            body['paragraphs'][f'P{paragraph_count}'] = {
                'attributes': dict(para.attrib),
                'text': para.text,
                'children': []
            }
            
            for child in para:
                body['paragraphs'][f'P{paragraph_count}']['children'].append({
                    'tag': child.tag,
                    'text': child.text,
                    'attributes': dict(child.attrib)
                })
    
    body['total_paragraphs'] = paragraph_count
    return body

def main():
    """Main analysis function"""
    specgen_dir = Path('/root/specificationGen')
    sg3_files = list(specgen_dir.glob('*.sg3Doc'))
    
    print("SpecGen V3 XML Analysis")
    print("=" * 50)
    
    for sg3_file in sg3_files:
        print(f"\nAnalyzing: {sg3_file.name}")
        print("-" * 30)
        
        root = parse_utf16_xml(sg3_file)
        if root is None:
            continue
            
        structure = analyze_document_structure(root)
        
        # Print summary
        print(f"Root element: {structure['root_tag']}")
        print(f"Properties: {len(structure['properties'])} items")
        print(f"Questions: {len(structure['questions'])} items")
        print(f"Styles: {len(structure['styles'])} items")
        print(f"Body paragraphs: {structure['body']['total_paragraphs']} items")
        
        # Save detailed analysis
        output_file = sg3_file.with_suffix('.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(structure, f, indent=2, ensure_ascii=False)
        
        print(f"Detailed analysis saved to: {output_file.name}")
        
        # Show some sample questions
        print("\nSample Questions:")
        for i, (q_id, q_data) in enumerate(structure['questions'].items()):
            if i >= 5:  # Show first 5 questions
                break
            print(f"  {q_id}: {q_data['attributes']}")

if __name__ == '__main__':
    main()