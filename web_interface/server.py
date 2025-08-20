#!/usr/bin/env python3
"""
Simple HTTP server for SpecGen Web Interface
"""

import os
import sys
import json
import logging
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import subprocess
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SpecGenHTTPRequestHandler(SimpleHTTPRequestHandler):
    """Custom request handler with API proxy capabilities"""
    
    def __init__(self, *args, **kwargs):
        # Set the directory to serve from
        super().__init__(*args, directory="/root/specgen/web_interface", **kwargs)
    
    def end_headers(self):
        # Add CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        super().end_headers()
    
    def do_OPTIONS(self):
        # Handle CORS preflight requests
        self.send_response(200)
        self.end_headers()
    
    def do_POST(self):
        # Handle API routes
        path = urlparse(self.path).path
        
        if path == '/api/generate-document':
            self.handle_document_generation()
        else:
            super().do_POST()
    
    def do_GET(self):
        # Handle download routes
        path = urlparse(self.path).path
        
        if path.startswith('/api/download/'):
            self.handle_download()
        else:
            super().do_GET()
    
    def handle_download(self):
        """Handle file download requests"""
        try:
            path = urlparse(self.path).path
            # Extract filename from path like /api/download/filename.docx
            filename = path.split('/')[-1]
            
            logger.info(f"Download request for: {filename}")
            
            # Security: only allow downloads from our documents directory
            file_path = Path('/tmp/specgen_documents') / filename
            
            logger.info(f"Looking for file at: {file_path}")
            
            # List all files in the directory for debugging
            docs_dir = Path('/tmp/specgen_documents')
            if docs_dir.exists():
                logger.info(f"Files in {docs_dir}: {list(docs_dir.glob('*.docx'))}")
            else:
                logger.error(f"Documents directory does not exist: {docs_dir}")
            
            if not file_path.exists() or not file_path.is_file():
                logger.error(f"File not found: {file_path}")
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'File not found')
                return
            
            # Send file
            self.send_response(200)
            self.send_header('Content-Type', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
            self.send_header('Content-Length', str(file_path.stat().st_size))
            self.end_headers()
            
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
            
            logger.info(f"Downloaded file: {filename}")
            
        except Exception as e:
            logger.error(f"Download error: {e}")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b'Download failed')
    
    def handle_document_generation(self):
        """Handle document generation API endpoint"""
        try:
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            logger.info(f"Document generation request: {data}")
            
            # Call the document generation service
            result = self.call_document_service(data)
            
            # Return response
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            
            response = {
                'success': True,
                'message': 'Document generated successfully',
                'result': result
            }
            
            self.wfile.write(json.dumps(response).encode('utf-8'))
            
        except Exception as e:
            logger.error(f"Error in document generation: {e}")
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            
            response = {
                'success': False,
                'error': str(e)
            }
            
            self.wfile.write(json.dumps(response).encode('utf-8'))
    
    def call_document_service(self, config):
        """Call the integrated document generation service"""
        try:
            # Import the integrated document generation service
            sys.path.append('/root/specgen')
            from integrated_docgen import IntegratedDocumentGenerator
            
            logger.info("🔄 Starting integrated document generation...")
            
            # Create generator instance
            generator = IntegratedDocumentGenerator()
            
            # Convert config format if needed
            document_config = self.convert_config_format(config)
            
            # Generate document
            result = generator.generate_from_config(document_config)
            
            logger.info(f"Document generation result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Document service error: {e}")
            raise
    
    def convert_config_format(self, config):
        """Convert web config format to generator format"""
        # Handle different config formats from wizard vs simple selection
        if 'panel' in config:
            # Already in correct format from wizard
            return config
        elif 'selected_panels' in config:
            # Convert from simple panel selection format
            selected_panels = config.get('selected_panels', [])
            if selected_panels:
                return {
                    'panel': selected_panels[0],  # Use first panel
                    'features': {},
                    'detection': {},
                    'notification': {},
                    'interfaces': {}
                }
        
        # Default minimal config
        return {
            'panel': {'panel_id': 'Default', 'id': None},
            'features': {},
            'detection': {},
            'notification': {},
            'interfaces': {}
        }
    
    def log_message(self, format, *args):
        """Override log message to use our logger"""
        logger.info(format % args)

def run_server(port=3000):
    """Start the HTTP server"""
    server_address = ('', port)
    httpd = HTTPServer(server_address, SpecGenHTTPRequestHandler)
    
    logger.info(f"SpecGen Web Interface starting on port {port}")
    logger.info(f"Access the interface at: http://localhost:{port}")
    logger.info("Press Ctrl+C to stop the server")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server shutting down...")
        httpd.shutdown()

if __name__ == '__main__':
    # Change to web interface directory
    os.chdir('/root/specgen/web_interface')
    
    # Start the server
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    run_server(port)