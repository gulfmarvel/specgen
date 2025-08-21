#!/usr/bin/env python3
"""
Bracketed Selection Processing Engine
Detects and processes [option1][option2][option3] patterns in paragraphs
"""

import re
import json
from typing import Dict, List, Tuple, Any, Optional
from collections import defaultdict

class BracketedSelectionEngine:
    """Process bracketed selections in paragraph text"""
    
    def __init__(self):
        self.bracket_pattern = re.compile(r'\[([^\]]+)\]')
        self.selection_cache = {}
        self.common_selections = self._define_common_selections()
    
    def _define_common_selections(self) -> Dict[str, Dict]:
        """Define common bracketed selection patterns"""
        return {
            'building_codes': {
                'pattern': ['IBC', 'NFPA 5000', 'OTHER'],
                'type': 'single_select',
                'default': 'IBC',
                'description': 'Building code selection'
            },
            'fire_codes': {
                'pattern': ['IFC', 'NFPA 1', 'OTHER'],
                'type': 'single_select',
                'default': 'NFPA 1',
                'description': 'Fire code selection'
            },
            'years': {
                'pattern': ['2000', '2003', '2006', '2009', '2012', '2015', '2018', '2021', 'OTHER'],
                'type': 'single_select',
                'default': '2021',
                'description': 'Edition year selection'
            },
            'nfpa_standards': {
                'pattern': ['NFPA 72', 'NFPA 101', 'NFPA 110', 'NFPA 13', 'NFPA 14', 'NFPA 20', 'OTHER'],
                'type': 'multi_select',
                'default': ['NFPA 72'],
                'description': 'NFPA standards selection'
            },
            'division_sections': {
                'pattern': ['and Division 1 Specification Sections,', 'none'],
                'type': 'include_exclude',
                'default': 'and Division 1 Specification Sections,',
                'description': 'Include/exclude division sections'
            },
            'power_supplies': {
                'pattern': ['120VAC', '240VAC', '24VDC', 'OTHER'],
                'type': 'single_select',
                'default': '120VAC',
                'description': 'Power supply voltage'
            },
            'wire_types': {
                'pattern': ['THHN', 'THWN', 'XHHW', 'FPL', 'FPLR', 'FPLP'],
                'type': 'multi_select',
                'default': ['THHN'],
                'description': 'Wire type selection'
            },
            'mounting_heights': {
                'pattern': ['80 inches', '96 inches', '106 inches', 'per ADA requirements'],
                'type': 'single_select',
                'default': 'per ADA requirements',
                'description': 'Device mounting height'
            }
        }
    
    def detect_bracketed_selections(self, text: str) -> List[Dict]:
        """Detect all bracketed selections in text"""
        if not text:
            return []
        
        selections = []
        matches = list(self.bracket_pattern.finditer(text))
        
        if not matches:
            return selections
        
        # Group consecutive brackets
        i = 0
        while i < len(matches):
            current_match = matches[i]
            group_start = current_match.start()
            group_options = [current_match.group(1)]
            last_end = current_match.end()
            
            # Look for consecutive brackets
            j = i + 1
            while j < len(matches):
                next_match = matches[j]
                # Check if brackets are consecutive (allowing only whitespace between)
                gap = text[last_end:next_match.start()].strip()
                if len(gap) == 0:
                    group_options.append(next_match.group(1))
                    last_end = next_match.end()
                    j += 1
                else:
                    break
            
            # Create selection entry
            selection = {
                'start_pos': group_start,
                'end_pos': last_end,
                'original_text': text[group_start:last_end],
                'options': group_options,
                'type': self._classify_selection_type(group_options),
                'selection_id': f"sel_{group_start}_{last_end}",
                'context': self._get_context(text, group_start, last_end)
            }
            
            # Try to match with common patterns
            selection['pattern_match'] = self._match_common_pattern(group_options)
            
            selections.append(selection)
            i = j if j > i + 1 else i + 1
        
        return selections
    
    def _classify_selection_type(self, options: List[str]) -> str:
        """Classify the type of bracketed selection"""
        options_lower = [opt.lower() for opt in options]
        
        # Single option (include/exclude)
        if len(options) == 1:
            return 'include_exclude'
        
        # Binary choice
        if len(options) == 2:
            if set(options_lower) & {'yes', 'no'} or set(options_lower) & {'none', 'na'}:
                return 'binary_choice'
            if options[0] and not options[1]:  # One option and empty
                return 'include_exclude'
        
        # Code/standard selections
        if any('ibc' in opt or 'nfpa' in opt or 'ifc' in opt or 'imc' in opt for opt in options_lower):
            return 'code_standard'
        
        # Year selections
        if all(opt.isdigit() and len(opt) == 4 and 1990 <= int(opt) <= 2030 for opt in options if opt.isdigit()):
            return 'year_selection'
        
        # Technical specifications
        if any(any(unit in opt.lower() for unit in ['vac', 'vdc', 'watt', 'amp', 'volt', 'ohm', 'db', 'hz', 'inch', 'feet', 'cd']) for opt in options):
            return 'technical_spec'
        
        # Multiple choice
        if len(options) > 2:
            return 'multi_select'
        
        return 'single_select'
    
    def _get_context(self, text: str, start: int, end: int, context_chars: int = 50) -> str:
        """Get context around bracketed selection"""
        context_start = max(0, start - context_chars)
        context_end = min(len(text), end + context_chars)
        
        prefix = "..." if context_start > 0 else ""
        suffix = "..." if context_end < len(text) else ""
        
        return prefix + text[context_start:context_end] + suffix
    
    def _match_common_pattern(self, options: List[str]) -> Optional[str]:
        """Match options against common patterns"""
        for pattern_name, pattern_info in self.common_selections.items():
            pattern_options = pattern_info['pattern']
            
            # Check for exact match
            if set(options) == set(pattern_options):
                return pattern_name
            
            # Check for subset match
            if set(options).issubset(set(pattern_options)):
                return pattern_name
        
        return None
    
    def process_selections(self, text: str, user_selections: Dict[str, Any]) -> str:
        """Process text with user selections applied"""
        if not text:
            return text
        
        # Detect all bracketed selections
        selections = self.detect_bracketed_selections(text)
        
        if not selections:
            return text
        
        # Sort selections by position (reverse order for replacement)
        selections.sort(key=lambda x: x['start_pos'], reverse=True)
        
        # Process each selection
        processed_text = text
        for selection in selections:
            selection_id = selection['selection_id']
            
            # Get user choice for this selection
            user_choice = user_selections.get(selection_id)
            
            if user_choice is None:
                # Use default based on type
                user_choice = self._get_default_selection(selection)
            
            # Replace bracketed text with user choice
            replacement = self._format_replacement(user_choice, selection)
            processed_text = (
                processed_text[:selection['start_pos']] +
                replacement +
                processed_text[selection['end_pos']:]
            )
        
        return processed_text
    
    def _get_default_selection(self, selection: Dict) -> Any:
        """Get default selection based on type and pattern"""
        selection_type = selection['type']
        options = selection['options']
        pattern_match = selection.get('pattern_match')
        
        # Check for pattern match defaults
        if pattern_match and pattern_match in self.common_selections:
            return self.common_selections[pattern_match].get('default', options[0] if options else '')
        
        # Type-based defaults
        if selection_type == 'include_exclude':
            return options[0] if options else ''
        elif selection_type == 'binary_choice':
            return 'Yes' if 'Yes' in options else options[0] if options else ''
        elif selection_type == 'year_selection':
            # Choose most recent year
            years = [int(opt) for opt in options if opt.isdigit()]
            return str(max(years)) if years else options[0]
        elif selection_type == 'code_standard':
            # Prefer NFPA or IBC
            for opt in options:
                if 'NFPA' in opt or 'IBC' in opt:
                    return opt
            return options[0] if options else ''
        else:
            # Default to first option
            return options[0] if options else ''
    
    def _format_replacement(self, user_choice: Any, selection: Dict) -> str:
        """Format the replacement text based on user choice"""
        if user_choice is None or user_choice == '':
            return ''
        
        selection_type = selection['type']
        
        # Handle different types
        if selection_type == 'include_exclude':
            return str(user_choice) if user_choice else ''
        elif selection_type == 'binary_choice':
            return str(user_choice)
        elif isinstance(user_choice, list):
            # Multiple selections - join with commas
            return ', '.join(str(choice) for choice in user_choice)
        else:
            return str(user_choice)
    
    def generate_selection_ui_data(self, text: str) -> List[Dict]:
        """Generate data for UI to present selection options"""
        selections = self.detect_bracketed_selections(text)
        
        ui_data = []
        for selection in selections:
            ui_item = {
                'id': selection['selection_id'],
                'type': selection['type'],
                'options': selection['options'],
                'context': selection['context'],
                'pattern': selection.get('pattern_match'),
                'default': self._get_default_selection(selection),
                'required': True if selection['type'] != 'include_exclude' else False
            }
            
            # Add pattern information if available
            if ui_item['pattern'] and ui_item['pattern'] in self.common_selections:
                pattern_info = self.common_selections[ui_item['pattern']]
                ui_item['description'] = pattern_info.get('description', '')
                ui_item['selection_type'] = pattern_info.get('type', 'single_select')
            
            ui_data.append(ui_item)
        
        return ui_data
    
    def batch_process_paragraphs(self, paragraphs: List[Dict], user_selections: Dict[str, Any]) -> List[Dict]:
        """Process multiple paragraphs with user selections"""
        processed_paragraphs = []
        
        for paragraph in paragraphs:
            # Extract text from paragraph
            text = self._extract_paragraph_text(paragraph)
            
            if text:
                # Process selections
                processed_text = self.process_selections(text, user_selections)
                
                # Update paragraph with processed text
                processed_paragraph = paragraph.copy()
                processed_paragraph['processed_text'] = processed_text
                processed_paragraph['original_text'] = text
                processed_paragraphs.append(processed_paragraph)
            else:
                processed_paragraphs.append(paragraph)
        
        return processed_paragraphs
    
    def _extract_paragraph_text(self, paragraph: Dict) -> str:
        """Extract text content from paragraph structure"""
        text_parts = []
        
        # Handle different paragraph structures
        if 'children' in paragraph:
            for child in paragraph['children']:
                if child.get('tag') == 'Text':
                    text_parts.append(child.get('text', ''))
        elif 'text' in paragraph:
            text_parts.append(paragraph['text'])
        elif 'content' in paragraph:
            text_parts.append(paragraph['content'])
        
        return ' '.join(text_parts).strip()

if __name__ == "__main__":
    # Test the bracketed selection engine
    engine = BracketedSelectionEngine()
    
    # Test text with various bracketed selections
    test_text = """
    Requirements of the following Model Building Code: [IBC][NFPA 5000][OTHER], 
    [2000][2003][2006][2009][2012][2015][2021][OTHER] Edition.
    
    The system shall operate on [120VAC][240VAC][24VDC] power supply.
    
    Mounting height shall be [80 inches][96 inches][per ADA requirements] above finished floor.
    
    Include [and Division 1 Specification Sections,][none] in the contract.
    """
    
    print("Original Text:")
    print(test_text)
    print("\n" + "="*60)
    
    # Detect selections
    selections = engine.detect_bracketed_selections(test_text)
    
    print("\nDetected Selections:")
    for sel in selections:
        print(f"  ID: {sel['selection_id']}")
        print(f"  Type: {sel['type']}")
        print(f"  Options: {sel['options']}")
        print(f"  Pattern Match: {sel.get('pattern_match')}")
        print(f"  Context: {sel['context']}")
        print()
    
    # Generate UI data
    ui_data = engine.generate_selection_ui_data(test_text)
    
    print("\nUI Data for Selections:")
    for item in ui_data:
        print(f"  {item['id']}: {item['options']}")
        print(f"    Type: {item['selection_type'] if 'selection_type' in item else item['type']}")
        print(f"    Default: {item['default']}")
        print(f"    Description: {item.get('description', 'N/A')}")
        print()
    
    # Test processing with user selections
    user_selections = {
        'sel_61_96': 'IBC',
        'sel_103_163': '2021',
        'sel_205_229': '120VAC',
        'sel_271_328': 'per ADA requirements',
        'sel_370_418': 'and Division 1 Specification Sections,'
    }
    
    processed_text = engine.process_selections(test_text, user_selections)
    
    print("\nProcessed Text with User Selections:")
    print(processed_text)