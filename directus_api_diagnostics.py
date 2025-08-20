#!/usr/bin/env python3
"""
Comprehensive Directus API Diagnostics Tool
Root cause analysis for 403 Forbidden errors when creating fields
"""

import requests
import json
import logging
from typing import Dict, List, Any, Optional
import subprocess
import time
from pathlib import Path

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class DirectusAPIDiagnostics:
    """Comprehensive diagnostics for Directus API issues"""
    
    def __init__(self, base_url: str = "http://localhost:8055", email: str = "admin@example.com", password: str = "password123"):
        self.base_url = base_url.rstrip('/')
        self.email = email
        self.password = password
        self.auth_token = None
        self.session = requests.Session()
        self.diagnostics_results = {}
        
    def run_all_diagnostics(self):
        """Run complete diagnostic suite"""
        logger.info("🔍 STARTING COMPREHENSIVE DIRECTUS API DIAGNOSTICS")
        logger.info("="*70)
        
        # 1. Network and connectivity checks
        self.check_network_connectivity()
        
        # 2. Authentication diagnostics
        self.diagnose_authentication()
        
        # 3. Permission system analysis
        self.analyze_permissions()
        
        # 4. API endpoint testing
        self.test_api_endpoints()
        
        # 5. Database connection checks
        self.check_database_connection()
        
        # 6. Docker container diagnostics
        self.diagnose_docker_containers()
        
        # 7. Directus configuration analysis
        self.analyze_directus_config()
        
        # 8. Token and session validation
        self.validate_token_session()
        
        # 9. CORS and security headers
        self.check_cors_security()
        
        # 10. Rate limiting and throttling
        self.check_rate_limiting()
        
        # Generate comprehensive report
        self.generate_diagnostic_report()
    
    def check_network_connectivity(self):
        """Test basic network connectivity to Directus"""
        logger.info("\n1️⃣ NETWORK CONNECTIVITY CHECKS")
        logger.info("-" * 50)
        
        results = {
            'health_check': False,
            'server_info': False,
            'response_time': None,
            'headers': {}
        }
        
        try:
            # Test health endpoint
            start_time = time.time()
            response = requests.get(f"{self.base_url}/server/health", timeout=5)
            response_time = (time.time() - start_time) * 1000
            
            results['response_time'] = f"{response_time:.2f}ms"
            results['health_check'] = response.status_code == 200
            results['headers'] = dict(response.headers)
            
            if results['health_check']:
                logger.info(f"✅ Health check passed (Response time: {results['response_time']})")
            else:
                logger.error(f"❌ Health check failed: {response.status_code}")
                
            # Test server info endpoint
            response = requests.get(f"{self.base_url}/server/info")
            results['server_info'] = response.status_code == 200
            
            if results['server_info']:
                server_data = response.json()['data']
                logger.info(f"✅ Server info accessible")
                logger.info(f"   Directus Version: {server_data.get('directus', {}).get('version', 'Unknown')}")
                results['directus_version'] = server_data.get('directus', {}).get('version')
                
        except requests.exceptions.ConnectionError as e:
            logger.error(f"❌ Connection error: {e}")
            results['error'] = str(e)
        except Exception as e:
            logger.error(f"❌ Unexpected error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['network'] = results
        
    def diagnose_authentication(self):
        """Detailed authentication diagnostics"""
        logger.info("\n2️⃣ AUTHENTICATION DIAGNOSTICS")
        logger.info("-" * 50)
        
        results = {
            'login_successful': False,
            'token_received': False,
            'token_type': None,
            'user_info': {}
        }
        
        try:
            # Attempt login
            auth_data = {
                "email": self.email,
                "password": self.password
            }
            
            logger.debug(f"Attempting login with: {self.email}")
            response = self.session.post(f"{self.base_url}/auth/login", json=auth_data)
            
            if response.status_code == 200:
                result = response.json()
                self.auth_token = result['data']['access_token']
                
                results['login_successful'] = True
                results['token_received'] = True
                results['token_type'] = 'Bearer'
                
                # Decode token (if JWT)
                try:
                    import base64
                    # JWT tokens have 3 parts separated by dots
                    token_parts = self.auth_token.split('.')
                    if len(token_parts) == 3:
                        # Decode payload (add padding if needed)
                        payload = token_parts[1]
                        payload += '=' * (4 - len(payload) % 4)
                        decoded = base64.b64decode(payload)
                        token_data = json.loads(decoded)
                        results['token_payload'] = token_data
                        logger.info(f"✅ Token decoded - User ID: {token_data.get('id')}")
                except:
                    pass
                
                self.session.headers.update({
                    'Authorization': f'Bearer {self.auth_token}',
                    'Content-Type': 'application/json'
                })
                
                logger.info("✅ Authentication successful")
                
                # Get current user info
                user_response = self.session.get(f"{self.base_url}/users/me")
                if user_response.status_code == 200:
                    user_data = user_response.json()['data']
                    results['user_info'] = {
                        'id': user_data.get('id'),
                        'email': user_data.get('email'),
                        'role': user_data.get('role'),
                        'status': user_data.get('status')
                    }
                    logger.info(f"   User Role: {user_data.get('role')}")
                    logger.info(f"   User Status: {user_data.get('status')}")
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                logger.error(f"   Response: {response.text}")
                results['error'] = response.text
                
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['authentication'] = results
        
    def analyze_permissions(self):
        """Deep dive into permission system"""
        logger.info("\n3️⃣ PERMISSION SYSTEM ANALYSIS")
        logger.info("-" * 50)
        
        if not self.auth_token:
            logger.error("❌ Not authenticated, skipping permission analysis")
            return
            
        results = {
            'roles': [],
            'permissions': [],
            'admin_access': False,
            'collection_permissions': {}
        }
        
        try:
            # Get all roles
            response = self.session.get(f"{self.base_url}/roles")
            if response.status_code == 200:
                roles = response.json()['data']
                results['roles'] = [{'id': r['id'], 'name': r['name'], 'admin': r.get('admin_access', False)} for r in roles]
                logger.info(f"✅ Found {len(roles)} roles")
                
                # Find admin role
                admin_role = next((r for r in roles if r.get('admin_access')), None)
                if admin_role:
                    results['admin_access'] = True
                    logger.info(f"   Admin Role: {admin_role['name']} (ID: {admin_role['id']})")
                    
                    # Get permissions for admin role
                    perm_response = self.session.get(f"{self.base_url}/permissions?filter[role][_eq]={admin_role['id']}")
                    if perm_response.status_code == 200:
                        permissions = perm_response.json()['data']
                        results['permissions'] = permissions
                        logger.info(f"   Admin has {len(permissions)} permission rules")
                        
                        # Check specific permissions
                        for perm in permissions:
                            collection = perm.get('collection')
                            action = perm.get('action')
                            if collection not in results['collection_permissions']:
                                results['collection_permissions'][collection] = []
                            results['collection_permissions'][collection].append(action)
                        
                        # Check for directus_fields permission
                        if 'directus_fields' in results['collection_permissions']:
                            logger.info(f"   ✅ Has directus_fields permissions: {results['collection_permissions']['directus_fields']}")
                        else:
                            logger.warning("   ⚠️ No explicit directus_fields permissions found")
                            
                        # Check for directus_collections permission  
                        if 'directus_collections' in results['collection_permissions']:
                            logger.info(f"   ✅ Has directus_collections permissions: {results['collection_permissions']['directus_collections']}")
                        else:
                            logger.warning("   ⚠️ No explicit directus_collections permissions found")
                            
        except Exception as e:
            logger.error(f"❌ Permission analysis error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['permissions'] = results
        
    def test_api_endpoints(self):
        """Test various API endpoints with different methods"""
        logger.info("\n4️⃣ API ENDPOINT TESTING")
        logger.info("-" * 50)
        
        if not self.auth_token:
            logger.error("❌ Not authenticated, skipping API tests")
            return
            
        endpoints_to_test = [
            ('GET', '/collections', 'List collections'),
            ('GET', '/fields', 'List all fields'),
            ('GET', '/permissions', 'List permissions'),
            ('GET', '/relations', 'List relations'),
            ('POST', '/collections', 'Create collection (dry run)'),
            ('POST', '/fields/test_collection', 'Create field (will fail)'),
            ('GET', '/activity', 'List activity'),
            ('GET', '/revisions', 'List revisions')
        ]
        
        results = {}
        
        for method, endpoint, description in endpoints_to_test:
            try:
                if method == 'GET':
                    response = self.session.get(f"{self.base_url}{endpoint}")
                elif method == 'POST':
                    # Dry run with minimal data
                    if 'collections' in endpoint:
                        data = {"collection": "test_dry_run", "meta": {"note": "Test"}}
                    else:
                        data = {"field": "test_field", "type": "string"}
                    response = self.session.post(f"{self.base_url}{endpoint}", json=data)
                
                status = response.status_code
                results[endpoint] = {
                    'method': method,
                    'status': status,
                    'description': description,
                    'success': status in [200, 201, 204, 400, 404]  # 400/404 expected for some tests
                }
                
                if status in [200, 201]:
                    logger.info(f"✅ {method} {endpoint}: {status} - {description}")
                elif status == 403:
                    logger.warning(f"⚠️ {method} {endpoint}: 403 FORBIDDEN - {description}")
                    # Get detailed error
                    try:
                        error_data = response.json()
                        results[endpoint]['error_details'] = error_data
                        logger.debug(f"   Error details: {error_data}")
                    except:
                        pass
                else:
                    logger.info(f"ℹ️ {method} {endpoint}: {status} - {description}")
                    
            except Exception as e:
                logger.error(f"❌ {method} {endpoint}: Error - {e}")
                results[endpoint] = {'error': str(e)}
                
        self.diagnostics_results['api_endpoints'] = results
        
    def check_database_connection(self):
        """Check database connectivity and permissions"""
        logger.info("\n5️⃣ DATABASE CONNECTION CHECKS")
        logger.info("-" * 50)
        
        results = {
            'postgres_running': False,
            'tables_exist': False,
            'directus_tables': []
        }
        
        try:
            # Check if PostgreSQL container is running
            container_check = subprocess.run(
                ['docker', 'ps', '--filter', 'name=specgen-postgres', '--format', '{{.Status}}'],
                capture_output=True,
                text=True
            )
            
            if 'Up' in container_check.stdout:
                results['postgres_running'] = True
                logger.info("✅ PostgreSQL container is running")
                
                # Check database tables
                table_check = subprocess.run(
                    ['docker', 'exec', 'specgen-postgres', 'psql', '-U', 'postgres', '-d', 'specgen', 
                     '-c', "SELECT tablename FROM pg_tables WHERE schemaname = 'public';"],
                    capture_output=True,
                    text=True
                )
                
                if table_check.returncode == 0:
                    tables = table_check.stdout.strip().split('\n')
                    directus_tables = [t.strip() for t in tables if 'directus' in t.lower()]
                    results['directus_tables'] = directus_tables
                    results['tables_exist'] = len(directus_tables) > 0
                    
                    logger.info(f"✅ Found {len(directus_tables)} Directus tables")
                    
                    # Check for our custom collections
                    custom_collections = ['panels', 'projects', 'paragraphs', 'questions']
                    for collection in custom_collections:
                        if collection in table_check.stdout:
                            logger.info(f"   ✅ Table '{collection}' exists")
                        else:
                            logger.warning(f"   ⚠️ Table '{collection}' not found")
            else:
                logger.error("❌ PostgreSQL container not running")
                
        except Exception as e:
            logger.error(f"❌ Database check error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['database'] = results
        
    def diagnose_docker_containers(self):
        """Docker container diagnostics"""
        logger.info("\n6️⃣ DOCKER CONTAINER DIAGNOSTICS")
        logger.info("-" * 50)
        
        results = {
            'containers': {},
            'network': None,
            'volumes': []
        }
        
        try:
            # Check all specgen containers
            containers = ['specgen-postgres', 'specgen-directus']
            
            for container in containers:
                container_info = subprocess.run(
                    ['docker', 'inspect', container],
                    capture_output=True,
                    text=True
                )
                
                if container_info.returncode == 0:
                    info = json.loads(container_info.stdout)[0]
                    state = info['State']
                    
                    results['containers'][container] = {
                        'running': state['Running'],
                        'status': state['Status'],
                        'started_at': state.get('StartedAt'),
                        'health': info.get('State', {}).get('Health', {}).get('Status', 'N/A')
                    }
                    
                    if state['Running']:
                        logger.info(f"✅ {container}: Running ({state['Status']})")
                    else:
                        logger.error(f"❌ {container}: Not running")
                        
                    # Check container logs for errors
                    logs = subprocess.run(
                        ['docker', 'logs', '--tail', '20', container],
                        capture_output=True,
                        text=True
                    )
                    
                    if 'error' in logs.stderr.lower() or 'error' in logs.stdout.lower():
                        logger.warning(f"   ⚠️ Recent errors found in {container} logs")
                        
            # Check Docker network
            network_check = subprocess.run(
                ['docker', 'network', 'inspect', 'specgen-network'],
                capture_output=True,
                text=True
            )
            
            if network_check.returncode == 0:
                results['network'] = 'specgen-network exists'
                logger.info("✅ Docker network configured")
                
        except Exception as e:
            logger.error(f"❌ Docker diagnostics error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['docker'] = results
        
    def analyze_directus_config(self):
        """Analyze Directus configuration and environment"""
        logger.info("\n7️⃣ DIRECTUS CONFIGURATION ANALYSIS")
        logger.info("-" * 50)
        
        results = {
            'env_vars': {},
            'extensions': [],
            'storage': {}
        }
        
        try:
            # Get Directus environment variables
            env_check = subprocess.run(
                ['docker', 'exec', 'specgen-directus', 'env'],
                capture_output=True,
                text=True
            )
            
            if env_check.returncode == 0:
                env_lines = env_check.stdout.strip().split('\n')
                directus_env = {}
                
                for line in env_lines:
                    if 'DIRECTUS' in line or 'DB_' in line or 'KEY' in line or 'SECRET' in line:
                        if '=' in line:
                            key, value = line.split('=', 1)
                            # Redact sensitive values
                            if 'PASSWORD' in key or 'SECRET' in key or 'KEY' in key:
                                value = '***REDACTED***'
                            directus_env[key] = value
                            
                results['env_vars'] = directus_env
                logger.info(f"✅ Found {len(directus_env)} Directus environment variables")
                
                # Check important configs
                important_configs = ['DB_CLIENT', 'DB_DATABASE', 'ADMIN_EMAIL', 'PUBLIC_URL']
                for config in important_configs:
                    if config in directus_env:
                        logger.info(f"   {config}: {directus_env[config]}")
                        
            # Check for extensions
            if self.auth_token:
                ext_response = self.session.get(f"{self.base_url}/extensions")
                if ext_response.status_code == 200:
                    extensions = ext_response.json()['data']
                    results['extensions'] = extensions
                    logger.info(f"✅ Found {len(extensions)} extensions")
                    
        except Exception as e:
            logger.error(f"❌ Configuration analysis error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['configuration'] = results
        
    def validate_token_session(self):
        """Validate token and session details"""
        logger.info("\n8️⃣ TOKEN AND SESSION VALIDATION")
        logger.info("-" * 50)
        
        if not self.auth_token:
            logger.error("❌ No token available")
            return
            
        results = {
            'token_valid': False,
            'refresh_available': False,
            'session_info': {}
        }
        
        try:
            # Validate current token
            response = self.session.get(f"{self.base_url}/users/me")
            if response.status_code == 200:
                results['token_valid'] = True
                logger.info("✅ Token is valid and active")
                
                # Try to refresh token
                refresh_response = self.session.post(f"{self.base_url}/auth/refresh")
                if refresh_response.status_code == 200:
                    results['refresh_available'] = True
                    logger.info("✅ Token refresh available")
                else:
                    logger.warning("⚠️ Token refresh not available")
                    
            else:
                logger.error(f"❌ Token validation failed: {response.status_code}")
                
        except Exception as e:
            logger.error(f"❌ Token validation error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['token_session'] = results
        
    def check_cors_security(self):
        """Check CORS and security headers"""
        logger.info("\n9️⃣ CORS AND SECURITY HEADERS")
        logger.info("-" * 50)
        
        results = {
            'cors_enabled': False,
            'security_headers': {},
            'allowed_origins': []
        }
        
        try:
            # Make OPTIONS request to check CORS
            response = requests.options(f"{self.base_url}/items/panels")
            
            cors_headers = {
                'Access-Control-Allow-Origin': response.headers.get('Access-Control-Allow-Origin'),
                'Access-Control-Allow-Methods': response.headers.get('Access-Control-Allow-Methods'),
                'Access-Control-Allow-Headers': response.headers.get('Access-Control-Allow-Headers'),
                'Access-Control-Allow-Credentials': response.headers.get('Access-Control-Allow-Credentials')
            }
            
            results['cors_enabled'] = cors_headers['Access-Control-Allow-Origin'] is not None
            results['security_headers'] = cors_headers
            
            if results['cors_enabled']:
                logger.info("✅ CORS is enabled")
                logger.info(f"   Allowed Origin: {cors_headers['Access-Control-Allow-Origin']}")
            else:
                logger.warning("⚠️ CORS not configured")
                
            # Check other security headers
            security_headers = {
                'X-Content-Type-Options': response.headers.get('X-Content-Type-Options'),
                'X-Frame-Options': response.headers.get('X-Frame-Options'),
                'X-XSS-Protection': response.headers.get('X-XSS-Protection'),
                'Content-Security-Policy': response.headers.get('Content-Security-Policy')
            }
            
            for header, value in security_headers.items():
                if value:
                    logger.info(f"   {header}: {value}")
                    
        except Exception as e:
            logger.error(f"❌ CORS check error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['cors_security'] = results
        
    def check_rate_limiting(self):
        """Check for rate limiting or throttling"""
        logger.info("\n🔟 RATE LIMITING AND THROTTLING")
        logger.info("-" * 50)
        
        results = {
            'rate_limited': False,
            'requests_made': 0,
            'rate_limit_headers': {}
        }
        
        try:
            # Make multiple rapid requests
            for i in range(10):
                response = self.session.get(f"{self.base_url}/server/health")
                results['requests_made'] += 1
                
                # Check for rate limit headers
                rate_headers = {
                    'X-RateLimit-Limit': response.headers.get('X-RateLimit-Limit'),
                    'X-RateLimit-Remaining': response.headers.get('X-RateLimit-Remaining'),
                    'X-RateLimit-Reset': response.headers.get('X-RateLimit-Reset'),
                    'Retry-After': response.headers.get('Retry-After')
                }
                
                if any(rate_headers.values()):
                    results['rate_limit_headers'] = rate_headers
                    results['rate_limited'] = True
                    logger.warning("⚠️ Rate limiting detected")
                    break
                    
                if response.status_code == 429:
                    results['rate_limited'] = True
                    logger.warning(f"⚠️ Rate limited at request {i+1}")
                    break
                    
            if not results['rate_limited']:
                logger.info(f"✅ No rate limiting detected ({results['requests_made']} requests made)")
                
        except Exception as e:
            logger.error(f"❌ Rate limit check error: {e}")
            results['error'] = str(e)
            
        self.diagnostics_results['rate_limiting'] = results
        
    def generate_diagnostic_report(self):
        """Generate comprehensive diagnostic report"""
        logger.info("\n" + "="*70)
        logger.info("📊 DIAGNOSTIC REPORT SUMMARY")
        logger.info("="*70)
        
        # Save detailed report to file
        report_path = Path('/root/specgen/directus_diagnostics_report.json')
        with open(report_path, 'w') as f:
            json.dump(self.diagnostics_results, f, indent=2, default=str)
        
        logger.info(f"\n📁 Detailed report saved to: {report_path}")
        
        # Identify root causes
        logger.info("\n🎯 IDENTIFIED ROOT CAUSES:")
        logger.info("-" * 50)
        
        root_causes = []
        
        # Check authentication issues
        if not self.diagnostics_results.get('authentication', {}).get('login_successful'):
            root_causes.append("Authentication failure - check credentials")
            
        # Check permission issues
        perms = self.diagnostics_results.get('permissions', {})
        if perms:
            if 'directus_fields' not in perms.get('collection_permissions', {}):
                root_causes.append("Missing directus_fields permissions - admin role needs field creation rights")
            if 'directus_collections' not in perms.get('collection_permissions', {}):
                root_causes.append("Missing directus_collections permissions - admin role needs collection creation rights")
                
        # Check API endpoint issues
        api_results = self.diagnostics_results.get('api_endpoints', {})
        forbidden_endpoints = [k for k, v in api_results.items() if v.get('status') == 403]
        if forbidden_endpoints:
            root_causes.append(f"403 Forbidden on endpoints: {', '.join(forbidden_endpoints)}")
            
        # Check database issues
        if not self.diagnostics_results.get('database', {}).get('postgres_running'):
            root_causes.append("PostgreSQL container not running")
            
        # Check Docker issues
        docker_results = self.diagnostics_results.get('docker', {})
        for container, info in docker_results.get('containers', {}).items():
            if not info.get('running'):
                root_causes.append(f"Docker container {container} not running")
                
        if root_causes:
            for i, cause in enumerate(root_causes, 1):
                logger.warning(f"{i}. {cause}")
        else:
            logger.info("✅ No critical issues found")
            
        # Provide recommendations
        logger.info("\n💡 RECOMMENDATIONS:")
        logger.info("-" * 50)
        
        recommendations = []
        
        if 'directus_fields' not in perms.get('collection_permissions', {}):
            recommendations.append("Grant explicit permissions for directus_fields collection to admin role")
            recommendations.append("Run: docker exec specgen-directus npx directus permissions:create --role <admin-role-id> --collection directus_fields --action create")
            
        if forbidden_endpoints:
            recommendations.append("Review and update Directus permissions configuration")
            recommendations.append("Consider using Directus CLI tools for permission management")
            recommendations.append("Check if Directus is running in production mode with strict permissions")
            
        if not recommendations:
            recommendations.append("System appears to be configured correctly")
            recommendations.append("Try creating fields through Directus Admin UI as a workaround")
            recommendations.append("Consider updating Directus to latest version for bug fixes")
            
        for i, rec in enumerate(recommendations, 1):
            logger.info(f"{i}. {rec}")
            
        return self.diagnostics_results

def main():
    """Run comprehensive diagnostics"""
    diagnostics = DirectusAPIDiagnostics()
    results = diagnostics.run_all_diagnostics()
    
    logger.info("\n" + "="*70)
    logger.info("✅ DIAGNOSTICS COMPLETE")
    logger.info("="*70)
    
    return results

if __name__ == '__main__':
    main()