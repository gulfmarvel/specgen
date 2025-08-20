#!/usr/bin/env python3
"""
Test Document Generation Integration
Tests the complete workflow from login to document generation
"""

import requests
import json
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentGenerationTest:
    def __init__(self):
        self.directus_api = "http://localhost:8055"
        self.web_api = "http://localhost:3001"
        self.token = None

    def test_login(self):
        """Test Directus login"""
        logger.info("🔐 Testing Directus login...")
        
        response = requests.post(f"{self.directus_api}/auth/login", json={
            "email": "admin@example.com",
            "password": "password123"
        })
        
        if response.status_code == 200:
            data = response.json()
            self.token = data['data']['access_token']
            logger.info("✅ Login successful")
            return True
        else:
            logger.error("❌ Login failed")
            return False

    def test_panel_access(self):
        """Test panel data access"""
        logger.info("📋 Testing panel access...")
        
        response = requests.get(f"{self.directus_api}/items/panels?limit=5", headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        })
        
        if response.status_code == 200:
            data = response.json()
            panels = data.get('data', [])
            logger.info(f"✅ Retrieved {len(panels)} panels")
            
            if panels:
                panel = panels[0]
                logger.info(f"   Sample panel: {panel.get('panel_id')} - {panel.get('name')}")
            return panels
        else:
            logger.error("❌ Panel access failed")
            return []

    def test_paragraph_access(self):
        """Test paragraph data access"""
        logger.info("📝 Testing paragraph access...")
        
        response = requests.get(f"{self.directus_api}/items/paragraphs?limit=5", headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        })
        
        if response.status_code == 200:
            data = response.json()
            paragraphs = data.get('data', [])
            logger.info(f"✅ Retrieved {len(paragraphs)} paragraphs")
            
            if paragraphs:
                paragraph = paragraphs[0]
                logger.info(f"   Sample: {paragraph.get('panel_paragraph_id')} - {paragraph.get('content', '')[:50]}...")
            return paragraphs
        else:
            logger.error("❌ Paragraph access failed")
            return []

    def test_web_interface(self):
        """Test web interface accessibility"""
        logger.info("🌐 Testing web interface...")
        
        response = requests.get(f"{self.web_api}/")
        
        if response.status_code == 200:
            logger.info("✅ Web interface accessible")
            logger.info(f"   Content length: {len(response.text)} bytes")
            return True
        else:
            logger.error("❌ Web interface not accessible")
            return False

    def test_document_generation_api(self, panels):
        """Test document generation API endpoint"""
        logger.info("📄 Testing document generation API...")
        
        if not panels:
            logger.warning("⚠️ No panels available for document generation test")
            return False
        
        # Use first panel for test
        test_config = {
            "project_name": f"test_project_{int(time.time())}",
            "selected_panels": [{
                "id": panels[0].get('id'),
                "panel_id": panels[0].get('panel_id'),
                "name": panels[0].get('name')
            }],
            "format": "docx",
            "include_images": True
        }
        
        response = requests.post(f"{self.web_api}/api/generate-document", 
                               json=test_config,
                               headers={"Content-Type": "application/json"})
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                logger.info("✅ Document generation API working")
                result = data.get('result', {})
                logger.info(f"   Generated: {result.get('document_path')}")
                logger.info(f"   Time: {result.get('generation_time')}")
                return True
            else:
                logger.error("❌ Document generation failed")
                return False
        else:
            logger.error("❌ Document generation API error")
            return False

    def get_system_stats(self):
        """Get system statistics"""
        logger.info("📊 Getting system statistics...")
        
        stats = {}
        
        # Panel count
        response = requests.get(f"{self.directus_api}/items/panels?aggregate[count]=*", headers={
            "Authorization": f"Bearer {self.token}"
        })
        if response.status_code == 200:
            data = response.json()
            stats['panels'] = data.get('data', [{}])[0].get('count', 0)
        
        # Paragraph count
        response = requests.get(f"{self.directus_api}/items/paragraphs?aggregate[count]=*", headers={
            "Authorization": f"Bearer {self.token}"
        })
        if response.status_code == 200:
            data = response.json()
            stats['paragraphs'] = data.get('data', [{}])[0].get('count', 0)
        
        # Media count
        response = requests.get(f"{self.directus_api}/items/media_assets?aggregate[count]=*", headers={
            "Authorization": f"Bearer {self.token}"
        })
        if response.status_code == 200:
            data = response.json()
            stats['media'] = data.get('data', [{}])[0].get('count', 0)
        
        logger.info("📈 System Statistics:")
        logger.info(f"   Panels: {stats.get('panels', 'Unknown')}")
        logger.info(f"   Paragraphs: {stats.get('paragraphs', 'Unknown'):,}")
        logger.info(f"   Media Assets: {stats.get('media', 'Unknown')}")
        
        return stats

    def run_full_test(self):
        """Run complete system test"""
        logger.info("🚀 STARTING SPECGEN SYSTEM TEST")
        logger.info("=" * 50)
        
        success_count = 0
        total_tests = 6
        
        # Test 1: Login
        if self.test_login():
            success_count += 1
        
        # Test 2: Panel access
        panels = self.test_panel_access()
        if panels:
            success_count += 1
        
        # Test 3: Paragraph access
        paragraphs = self.test_paragraph_access()
        if paragraphs:
            success_count += 1
        
        # Test 4: Web interface
        if self.test_web_interface():
            success_count += 1
        
        # Test 5: Document generation API
        if self.test_document_generation_api(panels):
            success_count += 1
        
        # Test 6: System stats
        stats = self.get_system_stats()
        if stats:
            success_count += 1
        
        # Summary
        logger.info("=" * 50)
        logger.info("🎯 TEST SUMMARY")
        logger.info(f"✅ Passed: {success_count}/{total_tests} tests")
        
        if success_count == total_tests:
            logger.info("🎉 ALL TESTS PASSED! System is ready for use.")
            logger.info("🌐 Access the web interface at: http://localhost:3001")
            logger.info("🔧 Access Directus admin at: http://localhost:8055")
        else:
            logger.warning(f"⚠️ {total_tests - success_count} tests failed")
        
        return success_count == total_tests

def main():
    """Main test function"""
    test = DocumentGenerationTest()
    success = test.run_full_test()
    return 0 if success else 1

if __name__ == '__main__':
    exit(main())