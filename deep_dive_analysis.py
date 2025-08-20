#!/usr/bin/env python3
"""
DEEP DIVE ANALYSIS: Original SpecGen V3 System Logic
Reverse engineering the complete workflow from user input to document generation
"""

import xml.etree.ElementTree as ET
import json
import sys
import os
from pathlib import Path
import re
from collections import defaultdict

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

def analyze_original_workflow():
    """Analyze the 8-step workflow of the original system"""
    print("🔍 DEEP DIVE: ORIGINAL SPECGEN WORKFLOW ANALYSIS")
    print("="*80)
    
    # Load the navigation workflow
    nav_file = Path('/root/specificationGen/Locales/USA NFPA English DIV16/Navigator.xml')
    root = parse_utf16_xml(nav_file)
    
    if root is None:
        print("❌ Could not load Navigator.xml")
        return
    
    workflow_analysis = {
        'steps': [],
        'workflow_logic': {},
        'user_input_points': [],
        'decision_points': []
    }
    
    # Analyze each navigation step
    for nav_step in root.findall('.//Navigator'):
        step_id = nav_step.get('ID')
        title = nav_step.find('Title')
        description = nav_step.find('Description')
        
        step_data = {
            'id': step_id,
            'title': title.text if title is not None else '',
            'description': description.text if description is not None else '',
            'type': 'unknown',
            'user_actions': [],
            'data_collected': []
        }
        
        # Analyze step type based on title and description
        title_text = step_data['title'].lower()
        desc_text = step_data['description'].lower()
        
        if 'select' in title_text and 'panel' in title_text:
            step_data['type'] = 'panel_selection'
            step_data['user_actions'] = ['select_panel', 'view_datasheet']
            step_data['data_collected'] = ['selected_panel_id']
            
        elif 'peripheral' in title_text or 'additional' in title_text:
            step_data['type'] = 'peripheral_selection'  
            step_data['user_actions'] = ['check_items', 'uncheck_items']
            step_data['data_collected'] = ['peripheral_list']
            
        elif 'project information' in title_text:
            step_data['type'] = 'project_info'
            step_data['user_actions'] = ['enter_project_details']
            step_data['data_collected'] = ['project_name', 'project_date', 'project_number']
            
        elif 'feature selection wizard' in title_text:
            step_data['type'] = 'feature_wizard'
            step_data['user_actions'] = ['answer_questions', 'make_bracketed_selections']
            step_data['data_collected'] = ['question_responses', 'bracketed_choices']
            
        elif 'header and footer' in title_text:
            step_data['type'] = 'document_formatting'
            step_data['user_actions'] = ['set_header', 'set_footer']
            step_data['data_collected'] = ['header_text', 'footer_text']
            
        elif 'add/modify or remove' in desc_text:
            step_data['type'] = 'paragraph_review'
            step_data['user_actions'] = ['check_uncheck_paragraphs', 'add_custom_paragraphs', 'delete_paragraphs']
            step_data['data_collected'] = ['paragraph_selections', 'custom_text']
            
        elif 'saving' in title_text and 'template' in title_text:
            step_data['type'] = 'save_template'
            step_data['user_actions'] = ['save_template']
            step_data['data_collected'] = ['template_name']
            
        elif 'generating' in title_text and 'specification' in title_text:
            step_data['type'] = 'document_generation'
            step_data['user_actions'] = ['generate_word_document']
            step_data['data_collected'] = ['final_document']
        
        workflow_analysis['steps'].append(step_data)
        
        # Identify critical user input points
        if step_data['type'] in ['panel_selection', 'peripheral_selection', 'feature_wizard']:
            workflow_analysis['user_input_points'].append(step_data)
        
        # Identify decision points that affect document content
        if step_data['type'] in ['feature_wizard', 'paragraph_review']:
            workflow_analysis['decision_points'].append(step_data)
    
    return workflow_analysis

def analyze_question_system():
    """Analyze how the question system (Q1, Q2, Q3, etc.) works"""
    print("\n🔍 DEEP DIVE: QUESTION SYSTEM ANALYSIS")
    print("="*60)
    
    # Load comprehensive analysis to get question data
    analysis_file = Path('/root/specgen/comprehensive_analysis.json')
    if not analysis_file.exists():
        print("❌ comprehensive_analysis.json not found")
        return
    
    with open(analysis_file, 'r') as f:
        data = json.load(f)
    
    question_analysis = {
        'question_groups': defaultdict(list),
        'panel_questions': {},
        'question_patterns': {},
        'selection_logic': {}
    }
    
    # Analyze questions by panel
    for panel_name, panel_data in data.get('templates', {}).items():
        questions = panel_data.get('questions', [])
        question_analysis['panel_questions'][panel_name] = questions
        
        # Group questions by type
        for q in questions:
            group = q.get('group', 'Unknown')
            qid = q.get('qid', 'Unknown')
            question_analysis['question_groups'][group].append({
                'panel': panel_name,
                'qid': qid
            })
    
    # Analyze question patterns
    for group, questions in question_analysis['question_groups'].items():
        pattern_data = {
            'panels_with_group': len(set(q['panel'] for q in questions)),
            'question_ids': list(set(q['qid'] for q in questions)),
            'frequency': len(questions)
        }
        question_analysis['question_patterns'][group] = pattern_data
    
    return question_analysis

def analyze_bracketed_selections():
    """Analyze how bracketed selections work in paragraphs"""
    print("\n🔍 DEEP DIVE: BRACKETED SELECTION ANALYSIS")
    print("="*60)
    
    # Load comprehensive analysis
    analysis_file = Path('/root/specgen/comprehensive_analysis.json')
    with open(analysis_file, 'r') as f:
        data = json.load(f)
    
    bracketed_analysis = {
        'selection_patterns': [],
        'common_selections': defaultdict(int),
        'selection_types': {},
        'paragraph_examples': []
    }
    
    # Find all bracketed selections in paragraphs
    bracket_pattern = r'\[([^\]]+)\]'
    
    # Analyze a sample of paragraphs from one template
    sample_template = data.get('templates', {}).get('4100ESVoiceDiv16', {})
    paragraphs = sample_template.get('paragraphs', [])[:100]  # Sample first 100
    
    for paragraph in paragraphs:
        para_text = extract_paragraph_text_from_analysis(paragraph)
        if para_text:
            # Find all bracketed selections
            matches = re.findall(bracket_pattern, para_text)
            if matches:
                # Find consecutive bracket groups
                consecutive_groups = find_consecutive_brackets(para_text)
                
                for group in consecutive_groups:
                    selection_type = classify_selection_type(group)
                    bracketed_analysis['selection_patterns'].append({
                        'paragraph_id': paragraph.get('id'),
                        'options': group,
                        'type': selection_type,
                        'context': para_text[:100] + '...'
                    })
                    
                    # Count common selections
                    for option in group:
                        bracketed_analysis['common_selections'][option] += 1
    
    return bracketed_analysis

def extract_paragraph_text_from_analysis(paragraph):
    """Extract text from paragraph structure"""
    text_parts = []
    for child in paragraph.get('children', []):
        if child.get('tag') == 'Text':
            text_parts.append(child.get('text', ''))
    return ' '.join(text_parts).strip()

def find_consecutive_brackets(text):
    """Find groups of consecutive bracketed selections"""
    bracket_pattern = r'\[([^\]]+)\]'
    groups = []
    
    # Find all matches with their positions
    matches = list(re.finditer(bracket_pattern, text))
    
    if not matches:
        return groups
    
    current_group = [matches[0].group(1)]
    last_end = matches[0].end()
    
    for match in matches[1:]:
        # Check if this bracket is immediately after the last one (allowing for spaces)
        gap = text[last_end:match.start()].strip()
        if len(gap) == 0:  # Consecutive brackets
            current_group.append(match.group(1))
        else:
            # New group
            if len(current_group) > 1:
                groups.append(current_group)
            current_group = [match.group(1)]
        last_end = match.end()
    
    # Don't forget the last group
    if len(current_group) > 1:
        groups.append(current_group)
    
    return groups

def classify_selection_type(options):
    """Classify the type of selection based on options"""
    options_lower = [opt.lower() for opt in options]
    
    # Code/standard selections
    if any('ibc' in opt or 'nfpa' in opt or 'ifc' in opt for opt in options_lower):
        return 'code_standard'
    
    # Year selections
    if all(opt.isdigit() and len(opt) == 4 and 1990 <= int(opt) <= 2030 for opt in options if opt.isdigit()):
        return 'year_selection'
    
    # Yes/No or binary choices
    if set(options_lower) & {'yes', 'no', 'none', 'na', 'not applicable'}:
        return 'binary_choice'
    
    # Technical specifications
    if any(word in ' '.join(options_lower) for word in ['watt', 'amp', 'volt', 'ohm', 'db', 'hz']):
        return 'technical_spec'
    
    return 'option_list'

def analyze_paragraph_filtering_logic():
    """Analyze how paragraphs are filtered based on user selections"""
    print("\n🔍 DEEP DIVE: PARAGRAPH FILTERING LOGIC")
    print("="*60)
    
    # Load comprehensive analysis
    analysis_file = Path('/root/specgen/comprehensive_analysis.json')
    with open(analysis_file, 'r') as f:
        data = json.load(f)
    
    filtering_analysis = {
        'selection_flags': {},
        'conditional_paragraphs': [],
        'dependency_chains': {},
        'inclusion_rules': {}
    }
    
    # Analyze paragraph selection flags
    sample_template = data.get('templates', {}).get('4100ESVoiceDiv16', {})
    paragraphs = sample_template.get('paragraphs', [])
    
    selection_stats = {
        'selected': 0,
        'not_selected': 0,
        'conditional': 0
    }
    
    for paragraph in paragraphs[:200]:  # Analyze first 200 paragraphs
        selected = paragraph.get('selected', '0')
        level = paragraph.get('level', '1')
        para_text = extract_paragraph_text_from_analysis(paragraph)
        
        if selected == '1':
            selection_stats['selected'] += 1
        elif selected == '0':
            selection_stats['not_selected'] += 1
        
        # Look for conditional language in paragraph text
        if para_text and any(word in para_text.lower() for word in ['when', 'if', 'where', 'unless', 'except']):
            selection_stats['conditional'] += 1
            filtering_analysis['conditional_paragraphs'].append({
                'id': paragraph.get('id'),
                'text': para_text[:100] + '...',
                'level': level,
                'selected': selected
            })
    
    filtering_analysis['selection_stats'] = selection_stats
    
    return filtering_analysis

def main():
    """Main analysis function"""
    print("🚀 STARTING COMPREHENSIVE DEEP DIVE ANALYSIS")
    print("="*80)
    
    # 1. Analyze the original workflow
    workflow_data = analyze_original_workflow()
    
    # 2. Analyze the question system
    question_data = analyze_question_system()
    
    # 3. Analyze bracketed selections
    bracket_data = analyze_bracketed_selections()
    
    # 4. Analyze paragraph filtering logic
    filtering_data = analyze_paragraph_filtering_logic()
    
    # Compile complete analysis
    complete_analysis = {
        'workflow_analysis': workflow_data,
        'question_system': question_data,
        'bracketed_selections': bracket_data,
        'paragraph_filtering': filtering_data,
        'key_insights': generate_key_insights(workflow_data, question_data, bracket_data, filtering_data)
    }
    
    # Save detailed analysis
    output_file = Path('/root/specgen/deep_dive_complete_analysis.json')
    with open(output_file, 'w') as f:
        json.dump(complete_analysis, f, indent=2, default=str)
    
    print(f"\n💾 COMPLETE ANALYSIS SAVED: {output_file}")
    
    # Print summary of key findings
    print_key_findings(complete_analysis)
    
    return complete_analysis

def generate_key_insights(workflow_data, question_data, bracket_data, filtering_data):
    """Generate key insights from the analysis"""
    insights = {
        'critical_workflow_steps': [],
        'question_system_logic': {},
        'selection_processing': {},
        'document_generation_keys': []
    }
    
    # Identify critical workflow steps
    if workflow_data:
        for step in workflow_data.get('steps', []):
            if step.get('type') in ['panel_selection', 'feature_wizard', 'paragraph_review']:
                insights['critical_workflow_steps'].append({
                    'step': step.get('title'),
                    'impact': 'affects_final_document',
                    'data_collected': step.get('data_collected', [])
                })
    
    # Analyze question system patterns
    if question_data:
        patterns = question_data.get('question_patterns', {})
        for group, pattern in patterns.items():
            insights['question_system_logic'][group] = {
                'affects_panels': pattern.get('panels_with_group', 0),
                'question_count': len(pattern.get('question_ids', [])),
                'importance': 'high' if 'Notification' in group or 'TrueAlarm' in group else 'medium'
            }
    
    # Analyze selection processing
    if bracket_data:
        selection_types = defaultdict(int)
        for pattern in bracket_data.get('selection_patterns', []):
            selection_types[pattern.get('type', 'unknown')] += 1
        
        insights['selection_processing'] = {
            'selection_type_distribution': dict(selection_types),
            'most_common_type': max(selection_types.items(), key=lambda x: x[1])[0] if selection_types else 'unknown',
            'processing_complexity': 'high' if len(selection_types) > 3 else 'medium'
        }
    
    # Document generation insights
    if filtering_data:
        stats = filtering_data.get('selection_stats', {})
        insights['document_generation_keys'] = [
            f"Default selected paragraphs: {stats.get('selected', 0)}",
            f"Conditional paragraphs: {stats.get('conditional', 0)}",
            f"Not selected by default: {stats.get('not_selected', 0)}",
            "Selection logic is paragraph-level with conditional dependencies"
        ]
    
    return insights

def print_key_findings(analysis):
    """Print key findings from the analysis"""
    print("\n🎯 KEY FINDINGS FROM DEEP DIVE ANALYSIS")
    print("="*60)
    
    insights = analysis.get('key_insights', {})
    
    print("\n📋 CRITICAL WORKFLOW STEPS:")
    for step in insights.get('critical_workflow_steps', []):
        print(f"   • {step.get('step')}: {step.get('impact')}")
        print(f"     Data: {', '.join(step.get('data_collected', []))}")
    
    print("\n❓ QUESTION SYSTEM LOGIC:")
    for group, logic in insights.get('question_system_logic', {}).items():
        print(f"   • {group}:")
        print(f"     - Affects {logic.get('affects_panels')} panels")
        print(f"     - {logic.get('question_count')} questions")
        print(f"     - Importance: {logic.get('importance')}")
    
    print("\n🔧 SELECTION PROCESSING:")
    processing = insights.get('selection_processing', {})
    print(f"   • Most common selection type: {processing.get('most_common_type')}")
    print(f"   • Processing complexity: {processing.get('processing_complexity')}")
    for sel_type, count in processing.get('selection_type_distribution', {}).items():
        print(f"   • {sel_type}: {count} instances")
    
    print("\n📄 DOCUMENT GENERATION KEYS:")
    for key in insights.get('document_generation_keys', []):
        print(f"   • {key}")

if __name__ == "__main__":
    main()