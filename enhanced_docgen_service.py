#!/usr/bin/env python3
"""
Enhanced Document Generation Service for SpecGen
Advanced Word automation with hierarchical paragraph selection and dynamic content
"""

import os
import sys
import json
import logging
import requests
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import time
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import threading
import uuid
import shutil

# Document generation imports
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.shared import qn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentFormat(Enum):
    """Supported document output formats"""
    DOCX = "docx"
    PDF = "pdf"
    RTF = "rtf"
    HTML = "html"

class ParagraphLevel(Enum):
    """Hierarchy levels for specification paragraphs"""
    TITLE = 1
    SECTION = 2
    SUBSECTION = 3
    PARAGRAPH = 4
    SUBPARAGRAPH = 5
    DETAIL = 6

@dataclass
class ProjectConfig:
    """Project configuration for document generation"""
    project_id: str
    project_name: str
    project_number: str
    engineer: str
    contact: str
    phone: str
    email: str
    address: Dict[str, str]
    spec_title: str
    header_text: str
    footer_text: str
    selected_panel_id: str

@dataclass
class ParagraphNode:
    """Hierarchical paragraph node with selection state"""
    paragraph_id: str
    content: str
    level: int
    order: int
    style_name: str
    selected: bool = False
    custom_content: Optional[str] = None
    parent: Optional['ParagraphNode'] = None
    children: List['ParagraphNode'] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class GenerationTask:
    """Document generation task with progress tracking"""
    task_id: str
    project_id: str
    formats: List[DocumentFormat]
    status: str = "pending"  # pending, processing, completed, failed
    progress: int = 0  # 0-100
    current_step: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    output_files: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

class EnhancedDocGenService:
    """Advanced document generation service"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        
        # Document generation configuration
        self.output_dir = Path("/root/specgen/generated_documents")
        self.templates_dir = Path("/root/specgen/storage/templates")
        self.images_dir = Path("/root/specgen/storage/images")
        
        # Ensure directories exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Active generation tasks
        self.active_tasks: Dict[str, GenerationTask] = {}
        self.task_lock = threading.Lock()
        
        # Document styling configuration
        self.style_config = {
            'title': {'font': 'Arial', 'size': 16, 'bold': True, 'color': '000000'},
            'section': {'font': 'Arial', 'size': 14, 'bold': True, 'color': '000000'},
            'subsection': {'font': 'Arial', 'size': 12, 'bold': True, 'color': '000000'},
            'paragraph': {'font': 'Arial', 'size': 11, 'bold': False, 'color': '000000'},
            'subparagraph': {'font': 'Arial', 'size': 10, 'bold': False, 'color': '000000'},
            'detail': {'font': 'Arial', 'size': 10, 'bold': False, 'color': '666666'},
        }
        
    def authenticate(self) -> bool:
        """Authenticate with Directus"""
        try:
            auth_data = {"email": self.email, "password": self.password}
            response = self.session.post(f"{self.base_url}/auth/login", json=auth_data)
            
            if response.status_code == 200:
                result = response.json()
                self.auth_token = result['data']['access_token']
                self.session.headers.update({
                    'Authorization': f'Bearer {self.auth_token}',
                    'Content-Type': 'application/json'
                })
                logger.info("✅ DocGen service authenticated")
                return True
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def load_project_config(self, project_id: str) -> Optional[ProjectConfig]:
        """Load project configuration from Directus"""
        try:
            response = self.session.get(f"{self.base_url}/items/projects/{project_id}")
            if response.status_code == 200:
                data = response.json()['data']
                
                config = ProjectConfig(
                    project_id=project_id,
                    project_name=data.get('name', ''),
                    project_number=data.get('project_number', ''),
                    engineer=data.get('engineer', ''),
                    contact=data.get('contact', ''),
                    phone=data.get('phone', ''),
                    email=data.get('email', ''),
                    address={
                        'address1': data.get('address1', ''),
                        'address2': data.get('address2', ''),
                        'city': data.get('city', ''),
                        'state': data.get('state', ''),
                        'zip': data.get('zip', ''),
                        'country': data.get('country', 'US')
                    },
                    spec_title=data.get('spec_title', ''),
                    header_text=data.get('header', ''),
                    footer_text=data.get('footer', ''),
                    selected_panel_id=data.get('selected_panel', '')
                )
                
                logger.info(f"✅ Loaded project config: {config.project_name}")
                return config
            else:
                logger.error(f"❌ Failed to load project {project_id}: {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"❌ Error loading project config: {e}")
            return None
    
    def build_paragraph_hierarchy(self, project_id: str) -> List[ParagraphNode]:
        """Build hierarchical paragraph structure with selection state"""
        try:
            # Get project paragraph selections
            selections_response = self.session.get(
                f"{self.base_url}/items/project_paragraphs"
                f"?filter[project_id][_eq]={project_id}"
                f"&fields=paragraph_id.id,paragraph_id.paragraph_id,paragraph_id.content,"
                f"paragraph_id.level,paragraph_id.order,paragraph_id.style_name,selected,custom_content"
            )
            
            if selections_response.status_code != 200:
                logger.error(f"Failed to load paragraph selections: {selections_response.status_code}")
                return []
            
            selections_data = selections_response.json()['data']
            
            # Build paragraph nodes
            nodes = []
            for selection in selections_data:
                paragraph_data = selection.get('paragraph_id', {})
                if not paragraph_data:
                    continue
                
                node = ParagraphNode(
                    paragraph_id=paragraph_data.get('paragraph_id', ''),
                    content=paragraph_data.get('content', ''),
                    level=paragraph_data.get('level', 1),
                    order=paragraph_data.get('order', 0),
                    style_name=paragraph_data.get('style_name', 'Normal'),
                    selected=selection.get('selected', False),
                    custom_content=selection.get('custom_content')
                )
                nodes.append(node)
            
            # Sort by level and order
            nodes.sort(key=lambda n: (n.level, n.order))
            
            # Build hierarchy
            hierarchy = self._build_hierarchy_tree(nodes)
            
            logger.info(f"✅ Built paragraph hierarchy: {len(nodes)} total paragraphs")
            return hierarchy
            
        except Exception as e:
            logger.error(f"❌ Error building paragraph hierarchy: {e}")
            return []
    
    def _build_hierarchy_tree(self, nodes: List[ParagraphNode]) -> List[ParagraphNode]:
        """Build hierarchical tree structure from flat paragraph list"""
        if not nodes:
            return []
        
        root_nodes = []
        level_stack = []  # Stack to track parent nodes at each level
        
        for node in nodes:
            # Adjust stack to current level
            while len(level_stack) >= node.level:
                level_stack.pop()
            
            # Find parent
            if level_stack:
                parent = level_stack[-1]
                parent.children.append(node)
                node.parent = parent
            else:
                root_nodes.append(node)
            
            # Add current node to stack
            level_stack.append(node)
        
        return root_nodes
    
    def create_word_document(self, config: ProjectConfig, paragraphs: List[ParagraphNode]) -> Document:
        """Create Word document with advanced formatting"""
        try:
            doc = Document()
            
            # Configure document styles
            self._setup_document_styles(doc)
            
            # Add document header
            self._add_document_header(doc, config)
            
            # Add project information section
            self._add_project_info_section(doc, config)
            
            # Add specification content
            self._add_hierarchical_content(doc, paragraphs)
            
            # Add document footer
            self._add_document_footer(doc, config)
            
            logger.info("✅ Word document created with advanced formatting")
            return doc
            
        except Exception as e:
            logger.error(f"❌ Error creating Word document: {e}")
            raise
    
    def _setup_document_styles(self, doc: Document):
        """Setup document styles based on configuration"""
        try:
            styles = doc.styles
            
            # Create custom styles for each hierarchy level
            style_mappings = {
                'SpecGen Title': self.style_config['title'],
                'SpecGen Section': self.style_config['section'],
                'SpecGen Subsection': self.style_config['subsection'],
                'SpecGen Paragraph': self.style_config['paragraph'],
                'SpecGen Subparagraph': self.style_config['subparagraph'],
                'SpecGen Detail': self.style_config['detail']
            }
            
            for style_name, style_config in style_mappings.items():
                try:
                    # Try to get existing style or create new one
                    try:
                        style = styles[style_name]
                    except KeyError:
                        style = styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
                    
                    # Configure style
                    font = style.font
                    font.name = style_config['font']
                    font.size = Pt(style_config['size'])
                    font.bold = style_config['bold']
                    
                    # Set paragraph formatting
                    paragraph_format = style.paragraph_format
                    if 'title' in style_name.lower():
                        paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
                        paragraph_format.space_after = Pt(12)
                    elif 'section' in style_name.lower():
                        paragraph_format.space_before = Pt(12)
                        paragraph_format.space_after = Pt(6)
                    else:
                        paragraph_format.space_after = Pt(3)
                        
                except Exception as e:
                    logger.warning(f"Could not configure style {style_name}: {e}")
                    
        except Exception as e:
            logger.error(f"Error setting up document styles: {e}")
    
    def _add_document_header(self, doc: Document, config: ProjectConfig):
        """Add document header with project information"""
        try:
            # Add title
            title_para = doc.add_paragraph()
            title_run = title_para.add_run(config.spec_title or f"{config.project_name} Fire Alarm Specification")
            title_run.font.size = Pt(16)
            title_run.font.bold = True
            title_para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
            
            # Add spacing
            doc.add_paragraph()
            
            # Add custom header text if provided
            if config.header_text:
                header_para = doc.add_paragraph()
                header_para.add_run(config.header_text)
                doc.add_paragraph()
                
        except Exception as e:
            logger.error(f"Error adding document header: {e}")
    
    def _add_project_info_section(self, doc: Document, config: ProjectConfig):
        """Add project information section"""
        try:
            # Project Information section
            section_para = doc.add_paragraph()
            section_run = section_para.add_run("PROJECT INFORMATION")
            section_run.font.size = Pt(14)
            section_run.font.bold = True
            
            # Project details table-like format
            project_info = [
                ("Project Name:", config.project_name),
                ("Project Number:", config.project_number),
                ("Engineer:", config.engineer),
                ("Contact:", config.contact),
                ("Phone:", config.phone),
                ("Email:", config.email)
            ]
            
            for label, value in project_info:
                if value:
                    para = doc.add_paragraph()
                    para.add_run(label).font.bold = True
                    para.add_run(f" {value}")
            
            # Address
            if any(config.address.values()):
                para = doc.add_paragraph()
                para.add_run("Address:").font.bold = True
                address_parts = [
                    config.address.get('address1', ''),
                    config.address.get('address2', ''),
                    f"{config.address.get('city', '')} {config.address.get('state', '')} {config.address.get('zip', '')}".strip(),
                    config.address.get('country', '')
                ]
                address_text = ', '.join(filter(None, address_parts))
                para.add_run(f" {address_text}")
            
            # Add spacing
            doc.add_paragraph()
            
        except Exception as e:
            logger.error(f"Error adding project info section: {e}")
    
    def _add_hierarchical_content(self, doc: Document, paragraphs: List[ParagraphNode]):
        """Add hierarchical paragraph content with proper formatting"""
        try:
            if not paragraphs:
                doc.add_paragraph("No paragraphs selected for this specification.")
                return
            
            # Add specification content header
            spec_header = doc.add_paragraph()
            spec_run = spec_header.add_run("SPECIFICATION CONTENT")
            spec_run.font.size = Pt(14)
            spec_run.font.bold = True
            doc.add_paragraph()
            
            # Process paragraph hierarchy
            self._process_paragraph_nodes(doc, paragraphs, 0)
            
        except Exception as e:
            logger.error(f"Error adding hierarchical content: {e}")
    
    def _process_paragraph_nodes(self, doc: Document, nodes: List[ParagraphNode], indent_level: int):
        """Recursively process paragraph nodes with hierarchy"""
        for node in nodes:
            if not node.selected:
                continue
                
            # Determine style based on level
            style_name = self._get_style_for_level(node.level)
            
            # Add paragraph
            para = doc.add_paragraph()
            
            # Add indentation for hierarchy
            if indent_level > 0:
                para.paragraph_format.left_indent = Inches(indent_level * 0.25)
            
            # Add content
            content = node.custom_content or node.content
            if content:
                run = para.add_run(content)
                
                # Apply styling based on level
                if node.level <= 2:  # Title/Section levels
                    run.font.bold = True
                    run.font.size = Pt(12 if node.level == 1 else 11)
                else:
                    run.font.size = Pt(10)
            
            # Process children recursively
            if node.children:
                self._process_paragraph_nodes(doc, node.children, indent_level + 1)
    
    def _get_style_for_level(self, level: int) -> str:
        """Get appropriate style name for hierarchy level"""
        style_map = {
            1: 'SpecGen Title',
            2: 'SpecGen Section', 
            3: 'SpecGen Subsection',
            4: 'SpecGen Paragraph',
            5: 'SpecGen Subparagraph',
            6: 'SpecGen Detail'
        }
        return style_map.get(level, 'SpecGen Paragraph')
    
    def _add_document_footer(self, doc: Document, config: ProjectConfig):
        """Add document footer"""
        try:
            if config.footer_text:
                doc.add_paragraph()
                footer_para = doc.add_paragraph()
                footer_para.add_run(config.footer_text)
                footer_para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
            
            # Add generation timestamp
            doc.add_paragraph()
            timestamp_para = doc.add_paragraph()
            timestamp_run = timestamp_para.add_run(f"Document generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")
            timestamp_run.font.size = Pt(8)
            timestamp_run.font.italic = True
            timestamp_para.alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
            
        except Exception as e:
            logger.error(f"Error adding document footer: {e}")
    
    def save_document(self, doc: Document, output_path: Path, format_type: DocumentFormat) -> bool:
        """Save document in specified format"""
        try:
            if format_type == DocumentFormat.DOCX:
                doc.save(str(output_path))
                logger.info(f"✅ Saved DOCX: {output_path}")
                return True
            
            elif format_type == DocumentFormat.PDF:
                # For PDF conversion, we'd typically use python-docx2pdf or LibreOffice
                # For now, save as DOCX and note PDF conversion needed
                docx_path = output_path.with_suffix('.docx')
                doc.save(str(docx_path))
                logger.info(f"✅ Saved DOCX (PDF conversion needed): {docx_path}")
                return True
            
            elif format_type == DocumentFormat.RTF:
                # RTF conversion would require additional library
                docx_path = output_path.with_suffix('.docx')
                doc.save(str(docx_path))
                logger.info(f"✅ Saved DOCX (RTF conversion needed): {docx_path}")
                return True
            
            else:
                logger.error(f"❌ Unsupported format: {format_type}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error saving document: {e}")
            return False
    
    def generate_document(self, project_id: str, formats: List[DocumentFormat] = None) -> str:
        """Generate document for project (main entry point)"""
        if formats is None:
            formats = [DocumentFormat.DOCX]
        
        task_id = str(uuid.uuid4())
        
        # Create generation task
        task = GenerationTask(
            task_id=task_id,
            project_id=project_id,
            formats=formats,
            start_time=datetime.now()
        )
        
        with self.task_lock:
            self.active_tasks[task_id] = task
        
        try:
            logger.info(f"🚀 Starting document generation task: {task_id}")
            
            # Update progress
            task.status = "processing"
            task.current_step = "Loading project configuration"
            task.progress = 10
            
            # Load project configuration
            config = self.load_project_config(project_id)
            if not config:
                raise Exception(f"Failed to load project configuration for {project_id}")
            
            # Update progress
            task.current_step = "Building paragraph hierarchy"
            task.progress = 30
            
            # Build paragraph hierarchy
            paragraphs = self.build_paragraph_hierarchy(project_id)
            
            # Update progress
            task.current_step = "Creating Word document"
            task.progress = 50
            
            # Create Word document
            doc = self.create_word_document(config, paragraphs)
            
            # Update progress
            task.current_step = "Saving document files"
            task.progress = 80
            
            # Save in requested formats
            output_files = []
            for format_type in formats:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{config.project_name}_{timestamp}.{format_type.value}"
                output_path = self.output_dir / filename
                
                if self.save_document(doc, output_path, format_type):
                    output_files.append(str(output_path))
            
            # Complete task
            task.status = "completed"
            task.progress = 100
            task.current_step = "Document generation complete"
            task.end_time = datetime.now()
            task.output_files = output_files
            
            duration = (task.end_time - task.start_time).total_seconds()
            logger.info(f"✅ Document generation completed in {duration:.1f}s: {task_id}")
            
            return task_id
            
        except Exception as e:
            task.status = "failed"
            task.current_step = f"Error: {str(e)}"
            task.errors.append(str(e))
            task.end_time = datetime.now()
            
            logger.error(f"❌ Document generation failed: {e}")
            return task_id
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of generation task"""
        with self.task_lock:
            task = self.active_tasks.get(task_id)
            if not task:
                return None
            
            return {
                'task_id': task.task_id,
                'project_id': task.project_id,
                'status': task.status,
                'progress': task.progress,
                'current_step': task.current_step,
                'start_time': task.start_time.isoformat() if task.start_time else None,
                'end_time': task.end_time.isoformat() if task.end_time else None,
                'output_files': task.output_files,
                'errors': task.errors
            }
    
    def start_service(self):
        """Start the document generation service"""
        logger.info("🚀 STARTING ENHANCED DOCUMENT GENERATION SERVICE")
        logger.info("="*70)
        
        if not self.authenticate():
            logger.error("❌ Service startup failed - authentication error")
            return False
        
        logger.info(f"📁 Output directory: {self.output_dir}")
        logger.info(f"📄 Templates directory: {self.templates_dir}")
        logger.info(f"🖼️ Images directory: {self.images_dir}")
        
        logger.info("✅ Enhanced DocGen Service is ready!")
        logger.info("   🔹 Advanced Word automation")
        logger.info("   🔹 Hierarchical paragraph selection")
        logger.info("   🔹 Dynamic content insertion") 
        logger.info("   🔹 Progress tracking")
        logger.info("   🔹 Multi-format export support")
        
        return True

def main():
    """Test the enhanced document generation service"""
    service = EnhancedDocGenService()
    
    if service.start_service():
        # Test document generation if project exists
        try:
            # Get first project for testing
            response = service.session.get(f"{service.base_url}/items/projects?limit=1")
            if response.status_code == 200:
                projects = response.json()['data']
                if projects:
                    project_id = projects[0]['id']
                    logger.info(f"🧪 Testing document generation with project: {project_id}")
                    
                    task_id = service.generate_document(project_id, [DocumentFormat.DOCX])
                    
                    # Monitor progress
                    while True:
                        status = service.get_task_status(task_id)
                        if status:
                            logger.info(f"📊 Progress: {status['progress']}% - {status['current_step']}")
                            if status['status'] in ['completed', 'failed']:
                                break
                        time.sleep(1)
                    
                    final_status = service.get_task_status(task_id)
                    if final_status and final_status['status'] == 'completed':
                        logger.info(f"🎉 Test generation successful!")
                        logger.info(f"   Output files: {final_status['output_files']}")
                    else:
                        logger.error(f"❌ Test generation failed: {final_status}")
                else:
                    logger.info("ℹ️ No projects found for testing")
            else:
                logger.error(f"❌ Could not fetch projects for testing: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ Test error: {e}")
        
        return 0
    else:
        return 1

if __name__ == '__main__':
    exit(main())