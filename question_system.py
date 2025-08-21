#!/usr/bin/env python3
"""
Q1-Q9 Question System Implementation
Maps panel-specific questions to paragraph filtering logic
"""

import json
from typing import Dict, List, Any, Optional

class QuestionSystem:
    """Implements the original SpecGen Q1-Q9 question system"""
    
    def __init__(self):
        self.questions = self._define_questions()
        self.panel_questions = self._define_panel_questions()
        self.question_paragraph_mappings = self._define_paragraph_mappings()
    
    def _define_questions(self) -> Dict[str, Dict]:
        """Define all Q1-Q9 questions with their options and logic"""
        return {
            'Q1': {
                'id': 'Q1',
                'group': 'TrueAlarm Non-Addressable Detectors',
                'text': 'Will the system include conventional (non-addressable) smoke and heat detectors?',
                'type': 'yes_no',
                'options': ['Yes', 'No'],
                'default': 'No',
                'affects_paragraphs': ['detection_conventional', 'wiring_conventional'],
                'description': 'Determines inclusion of conventional detector specifications'
            },
            
            'Q2': {
                'id': 'Q2', 
                'group': 'Network Annunciators',
                'text': 'Will the system include network annunciators for remote monitoring?',
                'type': 'yes_no',
                'options': ['Yes', 'No'],
                'default': 'No',
                'affects_paragraphs': ['network_annunciators', 'remote_monitoring'],
                'description': 'Controls network annunciator specifications'
            },
            
            'Q3': {
                'id': 'Q3',
                'group': 'TrueAlarm Devices',
                'text': 'Select the TrueAlarm addressable detection devices to include:',
                'type': 'multi_select',
                'options': [
                    'Photoelectric Smoke Detectors',
                    'Heat Detectors',
                    'Multi-Sensor Detectors',
                    'Duct Smoke Detectors',
                    'Beam Smoke Detectors',
                    'CO Detectors'
                ],
                'default': ['Photoelectric Smoke Detectors', 'Heat Detectors'],
                'affects_paragraphs': ['detection_addressable', 'truealarm_devices'],
                'description': 'Selects addressable detection device types'
            },
            
            'Q4': {
                'id': 'Q4',
                'group': 'TrueAlarm Devices',
                'text': 'Will the TrueAlarm devices require special environmental ratings?',
                'type': 'multi_select',
                'options': [
                    'Standard Environment',
                    'High Humidity/Corrosive',
                    'Explosion Proof',
                    'Outdoor/Weatherproof',
                    'Freezer/Cold Storage'
                ],
                'default': ['Standard Environment'],
                'affects_paragraphs': ['environmental_ratings', 'special_detectors'],
                'description': 'Environmental specifications for detectors'
            },
            
            'Q5': {
                'id': 'Q5',
                'group': 'TrueAlert Addressable Notification Appliances',
                'text': 'Select addressable notification appliances to include:',
                'type': 'multi_select',
                'options': [
                    'Addressable Horns',
                    'Addressable Strobes',
                    'Addressable Horn/Strobe Combinations',
                    'Addressable Speakers',
                    'Addressable LED Notification',
                    'Addressable Chimes'
                ],
                'default': ['Addressable Horn/Strobe Combinations'],
                'affects_paragraphs': ['notification_addressable', 'truealert_addressable'],
                'description': 'Addressable notification device selection'
            },
            
            'Q6': {
                'id': 'Q6',
                'group': 'TrueAlert Addressable Notification Appliances',
                'text': 'Will addressable notification appliances include self-test capability?',
                'type': 'yes_no',
                'options': ['Yes', 'No'],
                'default': 'Yes',
                'affects_paragraphs': ['self_test_notification', 'automated_testing'],
                'description': 'Self-test features for notification appliances'
            },
            
            'Q7': {
                'id': 'Q7',
                'group': 'Proposal Evaluation Criteria',
                'text': 'Include detailed proposal evaluation criteria in specification?',
                'type': 'yes_no',
                'options': ['Yes', 'No'],
                'default': 'Yes',
                'affects_paragraphs': ['proposal_criteria', 'evaluation_requirements'],
                'description': 'Include/exclude proposal evaluation section'
            },
            
            'Q8': {
                'id': 'Q8',
                'group': 'TrueAlert Non-Addressable Notification Appliances',
                'text': 'Select conventional notification appliances to include:',
                'type': 'multi_select',
                'options': [
                    'Conventional Horns',
                    'Conventional Strobes', 
                    'Conventional Horn/Strobe Combinations',
                    'Conventional Bells',
                    'Conventional Speakers'
                ],
                'default': ['Conventional Horn/Strobe Combinations'],
                'affects_paragraphs': ['notification_conventional', 'truealert_conventional'],
                'description': 'Conventional notification device selection'
            },
            
            'Q9': {
                'id': 'Q9',
                'group': 'TrueAlert Non-Addressable Notification Appliances',
                'text': 'What power/candela ratings are required for notification appliances?',
                'type': 'multi_select',
                'options': [
                    '15cd', '30cd', '75cd', '110cd', '177cd',
                    '1/4 watt', '1/2 watt', '1 watt', '2 watt'
                ],
                'default': ['75cd', '1 watt'],
                'affects_paragraphs': ['notification_ratings', 'candela_requirements'],
                'description': 'Power and candela specifications'
            }
        }
    
    def _define_panel_questions(self) -> Dict[str, List[str]]:
        """Define which questions apply to each panel type"""
        return {
            # 4100ES Series
            '4100ESVoiceDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4100ESSuppressionDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4100ESNetworkDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4100ESNetworkVoiceDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4100ESBasicDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            
            # 4010ES Series  
            '4010ESAddrDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4010ESAddrNetworkDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4010ESAddrSuppressionDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4010ESHybridDiv16': ['Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            '4010ESHybridNetworkDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            '4010ESHybridSuppressionDiv16': ['Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            
            # 4007ES Series
            '4007ESAddrDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4007ESAddrNetworkDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4007ESAddrSuppressionDiv16': ['Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8', 'Q9'],
            '4007ESHybridDiv16': ['Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            '4007ESHybridNetworkDiv16': ['Q1', 'Q2', 'Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            '4007ESHybridSuppressionDiv16': ['Q3', 'Q4', 'Q7', 'Q8', 'Q9'],
            
            # Other Panels
            '4006': ['Q1', 'Q2', 'Q3', 'Q4', 'Q5'],
            '4004R': ['Q1', 'Q2', 'Q4']
        }
    
    def _define_paragraph_mappings(self) -> Dict[str, List[str]]:
        """Map question responses to paragraph categories"""
        return {
            # Q1 - Conventional Detectors
            'detection_conventional': {
                'question': 'Q1',
                'condition': 'Yes',
                'paragraph_tags': ['CONVENTIONAL_DETECTION', 'ZONE_WIRING', 'EOL_RESISTORS']
            },
            
            # Q2 - Network Annunciators
            'network_annunciators': {
                'question': 'Q2',
                'condition': 'Yes',
                'paragraph_tags': ['NETWORK_ANNUNCIATOR', 'REMOTE_DISPLAY', 'NETWORK_COMM']
            },
            
            # Q3 - TrueAlarm Addressable Devices
            'detection_addressable': {
                'question': 'Q3',
                'condition': 'any_selected',
                'paragraph_tags': ['ADDRESSABLE_DETECTION', 'TRUEALARM', 'SLC_WIRING'],
                'option_mappings': {
                    'Photoelectric Smoke Detectors': ['PHOTO_SMOKE', 'SMOKE_SENSITIVITY'],
                    'Heat Detectors': ['HEAT_DETECTION', 'TEMPERATURE_RATING'],
                    'Multi-Sensor Detectors': ['MULTI_SENSOR', 'MULTI_CRITERIA'],
                    'Duct Smoke Detectors': ['DUCT_DETECTION', 'HVAC_SHUTDOWN'],
                    'Beam Smoke Detectors': ['BEAM_DETECTION', 'LINEAR_DETECTION'],
                    'CO Detectors': ['CO_DETECTION', 'CO_MONITORING']
                }
            },
            
            # Q5 - Addressable Notification
            'notification_addressable': {
                'question': 'Q5',
                'condition': 'any_selected',
                'paragraph_tags': ['ADDRESSABLE_NAC', 'TRUEALERT_ADDR', 'IDNAC'],
                'option_mappings': {
                    'Addressable Horns': ['ADDR_HORN', 'HORN_PATTERNS'],
                    'Addressable Strobes': ['ADDR_STROBE', 'STROBE_SYNC'],
                    'Addressable Horn/Strobe Combinations': ['ADDR_HORN_STROBE', 'AV_COMBO'],
                    'Addressable Speakers': ['ADDR_SPEAKER', 'VOICE_EVAC'],
                    'Addressable LED Notification': ['ADDR_LED', 'LED_NOTIFICATION'],
                    'Addressable Chimes': ['ADDR_CHIME', 'CHIME_PATTERNS']
                }
            },
            
            # Q6 - Self-Test Capability
            'self_test_notification': {
                'question': 'Q6',
                'condition': 'Yes',
                'paragraph_tags': ['SELF_TEST', 'AUTOMATED_TEST', 'TEST_REPORTING']
            },
            
            # Q7 - Proposal Criteria
            'proposal_criteria': {
                'question': 'Q7',
                'condition': 'Yes',
                'paragraph_tags': ['PROPOSAL_EVAL', 'SUBMITTAL_REQ', 'CONTRACTOR_QUAL']
            },
            
            # Q8 - Conventional Notification
            'notification_conventional': {
                'question': 'Q8',
                'condition': 'any_selected',
                'paragraph_tags': ['CONVENTIONAL_NAC', 'TRUEALERT_CONV', 'NAC_CIRCUITS'],
                'option_mappings': {
                    'Conventional Horns': ['CONV_HORN', 'HORN_CIRCUITS'],
                    'Conventional Strobes': ['CONV_STROBE', 'STROBE_CIRCUITS'],
                    'Conventional Horn/Strobe Combinations': ['CONV_HORN_STROBE', 'COMBO_CIRCUITS'],
                    'Conventional Bells': ['CONV_BELL', 'BELL_CIRCUITS'],
                    'Conventional Speakers': ['CONV_SPEAKER', 'SPEAKER_CIRCUITS']
                }
            },
            
            # Q9 - Power/Candela Ratings
            'notification_ratings': {
                'question': 'Q9',
                'condition': 'any_selected',
                'paragraph_tags': ['CANDELA_RATING', 'POWER_RATING', 'NOTIFICATION_SPEC'],
                'option_mappings': {
                    '15cd': ['15_CANDELA'],
                    '30cd': ['30_CANDELA'],
                    '75cd': ['75_CANDELA'],
                    '110cd': ['110_CANDELA'],
                    '177cd': ['177_CANDELA'],
                    '1/4 watt': ['QUARTER_WATT'],
                    '1/2 watt': ['HALF_WATT'],
                    '1 watt': ['ONE_WATT'],
                    '2 watt': ['TWO_WATT']
                }
            }
        }
    
    def get_questions_for_panel(self, panel_id: str) -> List[Dict]:
        """Get the list of questions for a specific panel"""
        question_ids = self.panel_questions.get(panel_id, [])
        questions = []
        
        for qid in question_ids:
            if qid in self.questions:
                questions.append(self.questions[qid])
        
        return questions
    
    def process_question_responses(self, panel_id: str, responses: Dict[str, Any]) -> Dict:
        """Process user responses and determine paragraph filtering"""
        filtering_rules = {
            'include_tags': [],
            'exclude_tags': [],
            'conditional_includes': {}
        }
        
        # Get questions for this panel
        panel_question_ids = self.panel_questions.get(panel_id, [])
        
        # Process each response
        for question_id, response in responses.items():
            if question_id not in panel_question_ids:
                continue
                
            # Apply paragraph mappings based on response
            for mapping_key, mapping in self.question_paragraph_mappings.items():
                if mapping.get('question') == question_id:
                    condition = mapping.get('condition')
                    
                    # Check if condition is met
                    if self._check_condition(condition, response):
                        # Add base tags
                        filtering_rules['include_tags'].extend(mapping.get('paragraph_tags', []))
                        
                        # Add option-specific tags
                        if 'option_mappings' in mapping and isinstance(response, list):
                            for selected_option in response:
                                if selected_option in mapping['option_mappings']:
                                    filtering_rules['include_tags'].extend(
                                        mapping['option_mappings'][selected_option]
                                    )
                    else:
                        # If condition not met, exclude these paragraphs
                        filtering_rules['exclude_tags'].extend(mapping.get('paragraph_tags', []))
        
        # Remove duplicates
        filtering_rules['include_tags'] = list(set(filtering_rules['include_tags']))
        filtering_rules['exclude_tags'] = list(set(filtering_rules['exclude_tags']))
        
        return filtering_rules
    
    def _check_condition(self, condition: str, response: Any) -> bool:
        """Check if a condition is met based on response"""
        if condition == 'Yes':
            return response == 'Yes'
        elif condition == 'No':
            return response == 'No'
        elif condition == 'any_selected':
            return bool(response) and (response != ['No'] if isinstance(response, list) else response != 'No')
        else:
            return False
    
    def export_question_schema(self) -> Dict:
        """Export complete question schema for frontend"""
        return {
            'questions': self.questions,
            'panel_mappings': self.panel_questions,
            'paragraph_mappings': self.question_paragraph_mappings
        }

if __name__ == "__main__":
    # Test the question system
    qs = QuestionSystem()
    
    # Test for 4100ESVoiceDiv16 panel
    panel_id = '4100ESVoiceDiv16'
    questions = qs.get_questions_for_panel(panel_id)
    
    print(f"Questions for {panel_id}:")
    for q in questions:
        print(f"  {q['id']}: {q['text']}")
        print(f"    Type: {q['type']}")
        print(f"    Options: {q['options']}")
        print(f"    Default: {q['default']}")
        print()
    
    # Test response processing
    test_responses = {
        'Q3': ['Photoelectric Smoke Detectors', 'Heat Detectors'],
        'Q4': ['Standard Environment'],
        'Q5': ['Addressable Horn/Strobe Combinations'],
        'Q6': 'Yes',
        'Q7': 'Yes',
        'Q8': ['Conventional Horn/Strobe Combinations'],
        'Q9': ['75cd', '1 watt']
    }
    
    filtering_rules = qs.process_question_responses(panel_id, test_responses)
    print(f"\nFiltering rules based on responses:")
    print(f"  Include tags: {filtering_rules['include_tags']}")
    print(f"  Exclude tags: {filtering_rules['exclude_tags']}")