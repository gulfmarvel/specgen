#!/usr/bin/env python3
"""
Comprehensive SpecGen V3 Architecture Analysis
Deep dive into every component of the legacy system
"""

import xml.etree.ElementTree as ET
import json
import sys
import os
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
        doc_start = xml_string.find('<SpecGen')
        if doc_start == -1:
            doc_start = xml_string.find('<Document')
        if doc_start == -1:
            doc_start = xml_string.find('<Navigator')
        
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

def analyze_main_specgen_config():
    """Analyze the main SpecGen.xml configuration"""
    print("🔍 ANALYZING MAIN SPECGEN CONFIGURATION")
    print("="*60)
    
    specgen_file = Path('/root/specificationGen/Locales/USA NFPA English DIV16/SpecGen.xml')
    root = parse_utf16_xml(specgen_file)
    
    if root is None:
        return None
    
    analysis = {
        'spec_gen_id': root.get('SpecGenID'),
        'version': root.get('Version'),
        'register_url': root.get('RegisterURL'),
        'product_lines': [],
        'panels': []
    }
    
    # Analyze Product Lines
    for product_line in root.find('ProductLines').findall('ProductLine'):
        pl_data = {
            'name': product_line.get('Name'),
            'colors': {
                'R1': product_line.get('R1Color'),
                'R2': product_line.get('R2Color'),
                'R3': product_line.get('R3Color'),
                'R4': product_line.get('R4Color'),
                'R5': product_line.get('R5Color'),
                'R6': product_line.get('R6Color')
            },
            'datasheet_url': product_line.get('DatasheetURL'),
            'groups': []
        }
        
        for group in product_line.findall('GroupName'):
            group_data = {
                'name': group.get('Name'),
                'panel_ids': [pid.text for pid in group.findall('PanelIDs')]
            }
            pl_data['groups'].append(group_data)
        
        analysis['product_lines'].append(pl_data)
    
    # Analyze Panels
    for panel in root.find('Panels').findall('Panel'):
        panel_data = {
            'id': panel.get('ID'),
            'filename': panel.find('FileName').text if panel.find('FileName') is not None else '',
            'version': panel.find('Version').text if panel.find('Version') is not None else '',
            'name': panel.find('Name').text if panel.find('Name') is not None else '',
            'description': panel.find('Description').text if panel.find('Description') is not None else '',
            'picture': panel.find('Picture').text if panel.find('Picture') is not None else '',
            'capacity': panel.find('Capacity').text if panel.find('Capacity') is not None else '',
            'when_to_choose': panel.find('WhentoChoose').text if panel.find('WhentoChoose') is not None else '',
            'datasheet': panel.find('Datasheet').text if panel.find('Datasheet') is not None else ''
        }
        analysis['panels'].append(panel_data)
    
    print(f"Found {len(analysis['product_lines'])} product lines")
    print(f"Found {len(analysis['panels'])} panels")
    
    return analysis

def analyze_navigation_flow():
    """Analyze the Navigation.xml workflow"""
    print("\n🔍 ANALYZING NAVIGATION WORKFLOW")
    print("="*60)
    
    nav_file = Path('/root/specificationGen/Locales/USA NFPA English DIV16/Navigation.xml')
    root = parse_utf16_xml(nav_file)
    
    if root is None:
        return None
    
    steps = []
    for step in root.findall('Step'):
        step_data = {
            'id': step.get('ID'),
            'title': step.get('Title'),
            'description': step.text.strip() if step.text else ''
        }
        steps.append(step_data)
    
    print(f"Found {len(steps)} workflow steps")
    for step in steps:
        print(f"  {step['id']}: {step['title']}")
    
    return steps

def analyze_template_files():
    """Analyze all template XML files"""
    print("\n🔍 ANALYZING TEMPLATE FILES")
    print("="*60)
    
    templates_dir = Path('/root/specificationGen/Locales/USA NFPA English DIV16')
    template_files = list(templates_dir.glob('*.xml'))
    template_files = [f for f in template_files if f.name not in ['SpecGen.xml', 'Navigation.xml']]
    
    templates_analysis = {}
    
    for template_file in template_files:
        print(f"📄 Analyzing: {template_file.name}")
        
        root = parse_utf16_xml(template_file)
        if root is None:
            continue
        
        if root.tag == 'Document':
            # This is a specification template
            analysis = analyze_specification_template(root, template_file.name)
            templates_analysis[template_file.stem] = analysis
    
    return templates_analysis

def analyze_specification_template(root, filename):
    """Analyze a single specification template"""
    analysis = {
        'filename': filename,
        'properties': {},
        'questions': [],
        'paragraphs': [],
        'styles': []
    }
    
    # Analyze Properties
    props = root.find('DocumentProperties')
    if props is not None:
        for prop in props:
            analysis['properties'][prop.tag] = {
                'value': prop.text,
                'attributes': dict(prop.attrib)
            }
    
    # Analyze Questions
    questions = root.find('DocumentQuestions')
    if questions is not None:
        screens = questions.find('Screens')
        if screens is not None:
            for screen in screens.findall('Screen'):
                for group in screen.findall('GroupName'):
                    for qid in group.findall('QID'):
                        analysis['questions'].append({
                            'group': group.get('Name'),
                            'qid': qid.text
                        })
    
    # Analyze Body Paragraphs
    body = root.find('DocumentBody')
    if body is not None:
        for i, para in enumerate(body.findall('Paragraph')):
            para_data = {
                'id': para.get('ID', f'P{i+1}'),
                'selected': para.get('Selected', '0'),
                'level': para.get('Level', '1'),
                'edited': para.get('Edited', '0'),
                'content': para.text.strip() if para.text else '',
                'style': '',
                'children': []
            }
            
            # Get paragraph style
            style_elem = para.find('StyleName')
            if style_elem is not None:
                para_data['style'] = style_elem.text
            
            # Get paragraph content
            for child in para:
                para_data['children'].append({
                    'tag': child.tag,
                    'text': child.text,
                    'attributes': dict(child.attrib)
                })
            
            analysis['paragraphs'].append(para_data)
    
    print(f"  📊 {len(analysis['properties'])} properties, {len(analysis['questions'])} question refs, {len(analysis['paragraphs'])} paragraphs")
    
    return analysis

def generate_integration_plan(specgen_analysis, templates_analysis):
    """Generate the integration plan for modern system"""
    print("\n🚀 GENERATING INTEGRATION ARCHITECTURE")
    print("="*60)
    
    plan = {
        'directus_collections': {},
        'data_migration_strategy': {},
        'api_design': {},
        'frontend_components': {}
    }
    
    # Design Directus Collections
    plan['directus_collections'] = {
        'panels': {
            'description': 'Fire alarm panel types and configurations',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'panel_id': {'type': 'string', 'unique': True},
                'name': {'type': 'string', 'required': True},
                'filename': {'type': 'string'},
                'description': {'type': 'text'},
                'picture': {'type': 'string'},
                'capacity': {'type': 'string'},
                'when_to_choose': {'type': 'text'},
                'datasheet_url': {'type': 'string'},
                'version': {'type': 'string'},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        },
        'projects': {
            'description': 'User projects with specifications',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'name': {'type': 'string', 'required': True},
                'project_number': {'type': 'string'},
                'project_date': {'type': 'date'},
                'engineer': {'type': 'string'},
                'contact': {'type': 'string'},
                'phone': {'type': 'string'},
                'email': {'type': 'string'},
                'address1': {'type': 'string'},
                'address2': {'type': 'string'},
                'city': {'type': 'string'},
                'state': {'type': 'string'},
                'zip': {'type': 'string'},
                'country': {'type': 'string'},
                'spec_title': {'type': 'string'},
                'header': {'type': 'text'},
                'footer': {'type': 'text'},
                'selected_panel': {'type': 'uuid', 'relation': 'panels'},
                'user': {'type': 'uuid', 'relation': 'directus_users'},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        },
        'paragraphs': {
            'description': 'Specification paragraph templates',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'paragraph_id': {'type': 'string', 'required': True},
                'panel': {'type': 'uuid', 'relation': 'panels'},
                'level': {'type': 'integer', 'default': 1},
                'style_name': {'type': 'string'},
                'content': {'type': 'text'},
                'selected_by_default': {'type': 'boolean', 'default': False},
                'order': {'type': 'integer'},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        },
        'questions': {
            'description': 'Configuration questions for customization',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'question_id': {'type': 'string', 'required': True},
                'panel': {'type': 'uuid', 'relation': 'panels'},
                'question_name': {'type': 'string'},
                'description': {'type': 'text'},
                'picture': {'type': 'string'},
                'when_to_choose': {'type': 'text'},
                'datasheet_url': {'type': 'string'},
                'related_paragraphs': {'type': 'text'},
                'selected_by_default': {'type': 'boolean', 'default': False},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        },
        'project_selections': {
            'description': 'User selections for project questions',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'project': {'type': 'uuid', 'relation': 'projects'},
                'question': {'type': 'uuid', 'relation': 'questions'},
                'selected': {'type': 'boolean', 'default': False},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        },
        'project_paragraphs': {
            'description': 'User selections for project paragraphs',
            'fields': {
                'id': {'type': 'uuid', 'primary_key': True},
                'project': {'type': 'uuid', 'relation': 'projects'},
                'paragraph': {'type': 'uuid', 'relation': 'paragraphs'},
                'selected': {'type': 'boolean', 'default': False},
                'custom_content': {'type': 'text'},
                'created_at': {'type': 'timestamp'},
                'updated_at': {'type': 'timestamp'}
            }
        }
    }
    
    # Data Migration Strategy
    plan['data_migration_strategy'] = {
        'step1_panels': f'Import {len(specgen_analysis["panels"])} panel definitions',
        'step2_templates': f'Import {len(templates_analysis)} specification templates',
        'step3_paragraphs': 'Import all paragraph content with hierarchy',
        'step4_questions': 'Import question definitions and relationships',
        'step5_images': 'Import product images and datasheets',
        'step6_validation': 'Validate data integrity and relationships'
    }
    
    # API Design
    plan['api_design'] = {
        'panels_api': '/api/panels - CRUD operations for panel management',
        'projects_api': '/api/projects - Project lifecycle management',
        'generation_api': '/api/generate/{project_id} - Document generation',
        'templates_api': '/api/templates - Template management',
        'questions_api': '/api/questions - Configuration questions'
    }
    
    # Frontend Components
    plan['frontend_components'] = {
        'panel_selector': 'Interactive panel selection with images and specs',
        'project_form': 'Comprehensive project information form',
        'question_wizard': 'Step-by-step configuration wizard',
        'paragraph_editor': 'Rich text editor for specification content',
        'document_preview': 'Real-time preview of generated specification',
        'dashboard': 'Project management dashboard'
    }
    
    return plan

def main():
    """Main analysis function"""
    print("🔥 COMPREHENSIVE SPECGEN V3 ARCHITECTURE ANALYSIS")
    print("="*80)
    
    # Analyze main configuration
    specgen_analysis = analyze_main_specgen_config()
    
    # Analyze navigation workflow
    navigation_analysis = analyze_navigation_flow()
    
    # Analyze template files
    templates_analysis = analyze_template_files()
    
    # Generate integration plan
    integration_plan = generate_integration_plan(specgen_analysis, templates_analysis)
    
    # Save comprehensive analysis
    output = {
        'specgen_config': specgen_analysis,
        'navigation_workflow': navigation_analysis,
        'templates': templates_analysis,
        'integration_plan': integration_plan,
        'summary': {
            'total_panels': len(specgen_analysis['panels']) if specgen_analysis else 0,
            'total_templates': len(templates_analysis),
            'workflow_steps': len(navigation_analysis) if navigation_analysis else 0,
            'estimated_paragraphs': sum(len(t['paragraphs']) for t in templates_analysis.values())
        }
    }
    
    # Save to JSON
    with open('/root/specgen/comprehensive_analysis.json', 'w') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"\n📊 ANALYSIS COMPLETE!")
    print(f"   - Panels: {output['summary']['total_panels']}")
    print(f"   - Templates: {output['summary']['total_templates']}")
    print(f"   - Workflow Steps: {output['summary']['workflow_steps']}")
    print(f"   - Total Paragraphs: {output['summary']['estimated_paragraphs']}")
    print(f"\n💾 Saved to: /root/specgen/comprehensive_analysis.json")
    
    return output

if __name__ == '__main__':
    main()