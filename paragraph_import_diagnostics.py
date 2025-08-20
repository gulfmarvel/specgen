#!/usr/bin/env python3
"""
Comprehensive Root Cause Analysis for Paragraph Import Stall
Deep dive investigation into why paragraph import stopped at 5,600
"""

import os
import sys
import json
import logging
import requests
import psycopg2
from pathlib import Path
from typing import Dict, List, Any, Optional
import time
import subprocess
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ParagraphImportDiagnostics:
    """Detailed diagnostics for paragraph import issues"""
    
    def __init__(self):
        self.base_url = "http://localhost:8055"
        self.email = "admin@example.com"
        self.password = "password123"
        self.auth_token = None
        self.session = requests.Session()
        self.diagnostics = {}
        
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
                logger.info("✅ Authentication successful")
                return True
            else:
                logger.error(f"❌ Authentication failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            return False
    
    def check_running_processes(self):
        """Check for any running import processes"""
        logger.info("🔍 CHECKING RUNNING PROCESSES")
        logger.info("="*60)
        
        try:
            # Check for python processes
            result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)
            processes = result.stdout.split('\n')
            
            import_processes = []
            python_processes = []
            
            for process in processes:
                if 'python' in process.lower() and any(keyword in process.lower() for keyword in ['import', 'specgen', 'enhanced']):
                    import_processes.append(process.strip())
                elif 'python' in process.lower():
                    python_processes.append(process.strip())
            
            logger.info(f"📊 Found {len(python_processes)} Python processes")
            logger.info(f"🔍 Found {len(import_processes)} potential import processes")
            
            if import_processes:
                logger.warning("⚠️ POTENTIAL IMPORT PROCESSES STILL RUNNING:")
                for proc in import_processes:
                    logger.warning(f"   {proc}")
            else:
                logger.info("✅ No import processes currently running")
            
            # Check system load
            load_result = subprocess.run(['uptime'], capture_output=True, text=True)
            logger.info(f"💻 System load: {load_result.stdout.strip()}")
            
            # Check memory usage
            mem_result = subprocess.run(['free', '-h'], capture_output=True, text=True)
            logger.info(f"🧠 Memory status:")
            for line in mem_result.stdout.split('\n')[1:3]:  # Show Mem and Swap lines
                if line.strip():
                    logger.info(f"   {line}")
            
            self.diagnostics['processes'] = {
                'import_processes': len(import_processes),
                'total_python_processes': len(python_processes),
                'system_load': load_result.stdout.strip(),
                'import_process_details': import_processes
            }
            
        except Exception as e:
            logger.error(f"❌ Error checking processes: {e}")
    
    def analyze_database_state(self):
        """Deep analysis of database state"""
        logger.info("\n🗄️ ANALYZING DATABASE STATE")
        logger.info("="*60)
        
        try:
            # Connect directly to PostgreSQL
            conn = psycopg2.connect(
                host="localhost",
                port="5432",
                database="specgen",
                user="postgres",
                password="password123"
            )
            cur = conn.cursor()
            
            # Check paragraph table structure
            cur.execute("""
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_name = 'paragraphs'
                ORDER BY ordinal_position;
            """)
            columns = cur.fetchall()
            
            logger.info(f"📋 Paragraphs table structure ({len(columns)} columns):")
            for col in columns:
                logger.info(f"   {col[0]}: {col[1]} {'NULL' if col[2] == 'YES' else 'NOT NULL'}")
            
            # Check current paragraph count with details
            cur.execute("""
                SELECT 
                    COUNT(*) as total_count,
                    COUNT(DISTINCT panel_id) as unique_panels,
                    MIN(date_created) as first_import,
                    MAX(date_created) as last_import,
                    COUNT(CASE WHEN date_created > NOW() - INTERVAL '1 hour' THEN 1 END) as recent_imports
                FROM paragraphs;
            """)
            stats = cur.fetchone()
            
            logger.info(f"📊 Paragraph statistics:")
            logger.info(f"   Total count: {stats[0]}")
            logger.info(f"   Unique panels: {stats[1]}")
            logger.info(f"   First import: {stats[2]}")
            logger.info(f"   Last import: {stats[3]}")
            logger.info(f"   Recent imports (1h): {stats[4]}")
            
            # Check for any stuck transactions or locks
            cur.execute("""
                SELECT 
                    pid, 
                    state, 
                    query_start,
                    state_change,
                    waiting,
                    query
                FROM pg_stat_activity 
                WHERE datname = 'specgen' 
                AND state != 'idle'
                AND pid != pg_backend_pid();
            """)
            active_queries = cur.fetchall()
            
            logger.info(f"🔄 Active database connections: {len(active_queries)}")
            if active_queries:
                logger.warning("⚠️ ACTIVE QUERIES DETECTED:")
                for query in active_queries:
                    logger.warning(f"   PID {query[0]}: {query[1]} - {query[5][:100]}...")
            else:
                logger.info("✅ No stuck database transactions")
            
            # Check for locks
            cur.execute("""
                SELECT 
                    l.locktype,
                    l.mode,
                    l.granted,
                    l.pid,
                    a.query
                FROM pg_locks l
                JOIN pg_stat_activity a ON l.pid = a.pid
                WHERE l.relation = 'paragraphs'::regclass;
            """)
            locks = cur.fetchall()
            
            if locks:
                logger.warning(f"⚠️ TABLE LOCKS DETECTED ({len(locks)}):")
                for lock in locks:
                    logger.warning(f"   {lock[0]} {lock[1]} - Granted: {lock[2]} - PID: {lock[3]}")
            else:
                logger.info("✅ No table locks detected")
            
            # Check paragraph distribution by panel
            cur.execute("""
                SELECT 
                    p.name as panel_name,
                    COUNT(par.id) as paragraph_count,
                    MAX(par.date_created) as last_paragraph_import
                FROM panels p
                LEFT JOIN paragraphs par ON p.id = par.panel_id
                GROUP BY p.id, p.name
                ORDER BY paragraph_count DESC;
            """)
            panel_distribution = cur.fetchall()
            
            logger.info(f"📊 Paragraph distribution by panel:")
            total_expected = 0
            for panel, count, last_import in panel_distribution[:10]:  # Show top 10
                logger.info(f"   {panel}: {count} paragraphs (last: {last_import})")
                # Estimate based on panel type
                if 'suppression' in panel.lower() or 'network' in panel.lower():
                    total_expected += 1200  # Complex panels
                elif 'voice' in panel.lower():
                    total_expected += 900   # Voice panels
                else:
                    total_expected += 600   # Basic panels
            
            logger.info(f"📈 Estimated total expected: ~{total_expected} paragraphs")
            current_count = stats[0]
            completion_rate = (current_count / total_expected) * 100 if total_expected > 0 else 0
            logger.info(f"📊 Import completion: {current_count}/{total_expected} ({completion_rate:.1f}%)")
            
            # Check for duplicate paragraphs
            cur.execute("""
                SELECT paragraph_id, panel_id, COUNT(*)
                FROM paragraphs
                GROUP BY paragraph_id, panel_id
                HAVING COUNT(*) > 1
                LIMIT 10;
            """)
            duplicates = cur.fetchall()
            
            if duplicates:
                logger.warning(f"⚠️ DUPLICATE PARAGRAPHS DETECTED ({len(duplicates)}):")
                for dup in duplicates:
                    logger.warning(f"   {dup[0]} (Panel: {dup[1]}): {dup[2]} copies")
            else:
                logger.info("✅ No duplicate paragraphs detected")
            
            # Store results
            self.diagnostics['database'] = {
                'total_paragraphs': current_count,
                'unique_panels_with_paragraphs': stats[1],
                'first_import': str(stats[2]) if stats[2] else None,
                'last_import': str(stats[3]) if stats[3] else None,
                'recent_imports': stats[4],
                'active_connections': len(active_queries),
                'table_locks': len(locks),
                'estimated_total': total_expected,
                'completion_percentage': completion_rate,
                'has_duplicates': len(duplicates) > 0
            }
            
            cur.close()
            conn.close()
            
        except Exception as e:
            logger.error(f"❌ Database analysis error: {e}")
    
    def check_import_log_files(self):
        """Analyze import log files for clues"""
        logger.info("\n📄 ANALYZING IMPORT LOG FILES")
        logger.info("="*60)
        
        try:
            log_files = [
                '/root/specgen/import_detailed.log',
                '/root/specgen/import_report.json',
                '/root/specgen/media_import_report.json'
            ]
            
            for log_file in log_files:
                log_path = Path(log_file)
                if log_path.exists():
                    stat = log_path.stat()
                    logger.info(f"📄 {log_file}:")
                    logger.info(f"   Size: {stat.st_size} bytes")
                    logger.info(f"   Modified: {datetime.fromtimestamp(stat.st_mtime)}")
                    
                    if log_file.endswith('.log'):
                        # Analyze last entries
                        with open(log_path, 'r') as f:
                            lines = f.readlines()
                        
                        if lines:
                            logger.info(f"   Last 5 entries:")
                            for line in lines[-5:]:
                                logger.info(f"     {line.strip()}")
                        
                        # Count error patterns
                        error_count = sum(1 for line in lines if 'ERROR' in line or '❌' in line)
                        warning_count = sum(1 for line in lines if 'WARNING' in line or '⚠️' in line)
                        batch_count = sum(1 for line in lines if 'Processing batch' in line)
                        
                        logger.info(f"   Errors: {error_count}, Warnings: {warning_count}")
                        logger.info(f"   Batches processed: {batch_count}")
                        
                        # Find last successful batch
                        last_batch = None
                        for line in reversed(lines):
                            if 'Batch' in line and 'imported' in line:
                                last_batch = line.strip()
                                break
                        
                        if last_batch:
                            logger.info(f"   Last successful: {last_batch}")
                    
                    elif log_file.endswith('.json'):
                        # Parse JSON report
                        try:
                            with open(log_path, 'r') as f:
                                report = json.load(f)
                            
                            if 'import_stats' in report:
                                stats = report['import_stats']
                                logger.info(f"   Report summary:")
                                logger.info(f"     Paragraphs imported: {stats.get('paragraphs_imported', 0)}")
                                logger.info(f"     Paragraphs failed: {stats.get('paragraphs_failed', 0)}")
                                logger.info(f"     Import duration: {stats.get('duration_seconds', 0):.1f}s")
                        except json.JSONDecodeError:
                            logger.warning(f"   ⚠️ Could not parse JSON report")
                else:
                    logger.warning(f"⚠️ Log file not found: {log_file}")
            
        except Exception as e:
            logger.error(f"❌ Error analyzing log files: {e}")
    
    def check_directus_api_status(self):
        """Check Directus API health and paragraph endpoints"""
        logger.info("\n🌐 CHECKING DIRECTUS API STATUS")
        logger.info("="*60)
        
        try:
            # Health check
            response = requests.get(f"{self.base_url}/server/health", timeout=10)
            logger.info(f"🏥 Health check: {response.status_code}")
            
            # Check paragraph endpoint performance
            start_time = time.time()
            response = self.session.get(f"{self.base_url}/items/paragraphs?limit=1")
            end_time = time.time()
            
            if response.status_code == 200:
                logger.info(f"📊 Paragraph endpoint: {response.status_code} ({end_time - start_time:.2f}s)")
            else:
                logger.error(f"❌ Paragraph endpoint error: {response.status_code}")
            
            # Check if we can create a test paragraph
            test_paragraph = {
                'paragraph_id': 'TEST_DIAGNOSTIC',
                'panel_id': None,  # Will set to first panel
                'level': 1,
                'order': 1,
                'style_name': 'Test',
                'content': 'Diagnostic test paragraph',
                'selected_by_default': False
            }
            
            # Get first panel UUID
            panels_resp = self.session.get(f"{self.base_url}/items/panels?limit=1")
            if panels_resp.status_code == 200:
                panels = panels_resp.json()['data']
                if panels:
                    test_paragraph['panel_id'] = panels[0]['id']
                    
                    # Try to create test paragraph
                    test_resp = self.session.post(f"{self.base_url}/items/paragraphs", json=test_paragraph)
                    
                    if test_resp.status_code in [200, 201]:
                        logger.info("✅ Test paragraph creation successful")
                        # Clean up - delete test paragraph
                        try:
                            test_id = test_resp.json()['data']['id']
                            self.session.delete(f"{self.base_url}/items/paragraphs/{test_id}")
                        except:
                            pass
                    elif test_resp.status_code == 400 and 'duplicate' in test_resp.text.lower():
                        logger.info("✅ Duplicate detection working (test paragraph exists)")
                    else:
                        logger.error(f"❌ Test paragraph creation failed: {test_resp.status_code}")
                        logger.error(f"   Response: {test_resp.text}")
            
            # Check API rate limiting
            start_time = time.time()
            for i in range(5):
                response = self.session.get(f"{self.base_url}/items/paragraphs?limit=1&offset={i}")
                if response.status_code == 429:
                    logger.warning("⚠️ API rate limiting detected")
                    break
            end_time = time.time()
            
            avg_time = (end_time - start_time) / 5
            logger.info(f"📈 Average API response time: {avg_time:.3f}s")
            
            if avg_time > 2.0:
                logger.warning("⚠️ API responses are slow (>2s average)")
            
            self.diagnostics['api'] = {
                'health_status': response.status_code,
                'paragraph_endpoint_working': response.status_code == 200,
                'average_response_time': avg_time,
                'rate_limited': False  # Would be set if 429 detected
            }
            
        except Exception as e:
            logger.error(f"❌ API status check error: {e}")
    
    def check_docker_containers_detailed(self):
        """Detailed Docker container analysis"""
        logger.info("\n🐳 DETAILED DOCKER CONTAINER ANALYSIS")
        logger.info("="*60)
        
        try:
            # Check container status
            containers = ['specgen-postgres', 'specgen-directus']
            
            for container in containers:
                logger.info(f"\n🔍 Analyzing {container}:")
                
                # Get container info
                inspect_result = subprocess.run(
                    ['docker', 'inspect', container],
                    capture_output=True, text=True
                )
                
                if inspect_result.returncode == 0:
                    info = json.loads(inspect_result.stdout)[0]
                    state = info['State']
                    
                    logger.info(f"   Status: {state['Status']}")
                    logger.info(f"   Running: {state['Running']}")
                    logger.info(f"   Started: {state.get('StartedAt', 'Unknown')}")
                    
                    if 'Health' in state:
                        logger.info(f"   Health: {state['Health'].get('Status', 'No health check')}")
                    
                    # Check recent logs for errors
                    logs_result = subprocess.run(
                        ['docker', 'logs', '--tail', '50', container],
                        capture_output=True, text=True
                    )
                    
                    if logs_result.returncode == 0:
                        logs = logs_result.stdout + logs_result.stderr
                        error_lines = [line for line in logs.split('\n') if 
                                     any(keyword in line.lower() for keyword in ['error', 'fatal', 'fail', 'exception'])]
                        
                        if error_lines:
                            logger.warning(f"   ⚠️ Recent errors in {container}:")
                            for error in error_lines[-5:]:  # Last 5 errors
                                logger.warning(f"     {error}")
                        else:
                            logger.info(f"   ✅ No recent errors in logs")
                    
                    # Check resource usage
                    stats_result = subprocess.run(
                        ['docker', 'stats', '--no-stream', '--format', 
                         'table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}',
                         container],
                        capture_output=True, text=True
                    )
                    
                    if stats_result.returncode == 0:
                        stats_lines = stats_result.stdout.strip().split('\n')
                        if len(stats_lines) > 1:
                            logger.info(f"   📊 Resource usage: {stats_lines[1]}")
                
                else:
                    logger.error(f"   ❌ Could not inspect {container}")
            
        except Exception as e:
            logger.error(f"❌ Docker analysis error: {e}")
    
    def identify_root_causes(self):
        """Analyze all diagnostics and identify root causes"""
        logger.info("\n🎯 ROOT CAUSE ANALYSIS")
        logger.info("="*60)
        
        root_causes = []
        recommendations = []
        
        # Analyze database state
        db_info = self.diagnostics.get('database', {})
        if db_info:
            current_count = db_info.get('total_paragraphs', 0)
            completion_rate = db_info.get('completion_percentage', 0)
            
            if current_count == 5600 and completion_rate < 50:
                root_causes.append("Import stopped at exactly 5,600 paragraphs - likely batch processing limit reached")
                recommendations.append("Check batch processing configuration and memory limits")
            
            if db_info.get('active_connections', 0) > 0:
                root_causes.append("Active database connections detected - possible stuck transactions")
                recommendations.append("Kill stuck database connections and restart import")
            
            if db_info.get('table_locks', 0) > 0:
                root_causes.append("Table locks detected on paragraphs table")
                recommendations.append("Clear table locks and restart import process")
            
            recent_imports = db_info.get('recent_imports', 0)
            if recent_imports == 0:
                root_causes.append("No recent paragraph imports - process has stopped")
                recommendations.append("Restart paragraph import from current position")
        
        # Analyze process state
        process_info = self.diagnostics.get('processes', {})
        if process_info and process_info.get('import_processes', 0) == 0:
            root_causes.append("No import processes currently running")
            recommendations.append("Resume paragraph import process")
        
        # Analyze API state
        api_info = self.diagnostics.get('api', {})
        if api_info:
            if not api_info.get('paragraph_endpoint_working', True):
                root_causes.append("Paragraph API endpoint not responding properly")
                recommendations.append("Restart Directus container to fix API issues")
            
            if api_info.get('average_response_time', 0) > 2.0:
                root_causes.append("API responses are very slow - performance bottleneck")
                recommendations.append("Optimize database queries or increase container resources")
        
        # Display findings
        if root_causes:
            logger.warning("🚨 IDENTIFIED ROOT CAUSES:")
            for i, cause in enumerate(root_causes, 1):
                logger.warning(f"   {i}. {cause}")
        else:
            logger.info("✅ No obvious root causes identified")
        
        if recommendations:
            logger.info("\n💡 RECOMMENDED ACTIONS:")
            for i, rec in enumerate(recommendations, 1):
                logger.info(f"   {i}. {rec}")
        
        return root_causes, recommendations
    
    def generate_diagnostic_report(self):
        """Generate comprehensive diagnostic report"""
        logger.info("\n📋 GENERATING DIAGNOSTIC REPORT")
        logger.info("="*60)
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'issue': 'Paragraph import stalled at 5,600 records',
            'diagnostics': self.diagnostics,
            'summary': {
                'current_paragraph_count': self.diagnostics.get('database', {}).get('total_paragraphs', 0),
                'estimated_completion': self.diagnostics.get('database', {}).get('completion_percentage', 0),
                'running_processes': self.diagnostics.get('processes', {}).get('import_processes', 0),
                'api_healthy': self.diagnostics.get('api', {}).get('paragraph_endpoint_working', False)
            }
        }
        
        # Save report
        report_file = Path('/root/specgen/paragraph_import_diagnostics.json')
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📄 Diagnostic report saved: {report_file}")
        
        return report

def main():
    """Execute comprehensive paragraph import diagnostics"""
    logger.info("🔍 STARTING PARAGRAPH IMPORT ROOT CAUSE ANALYSIS")
    logger.info("="*70)
    
    diagnostics = ParagraphImportDiagnostics()
    
    # Authenticate
    if not diagnostics.authenticate():
        return 1
    
    # Run all diagnostic checks
    diagnostics.check_running_processes()
    diagnostics.analyze_database_state()
    diagnostics.check_import_log_files()
    diagnostics.check_directus_api_status()
    diagnostics.check_docker_containers_detailed()
    
    # Identify root causes
    root_causes, recommendations = diagnostics.identify_root_causes()
    
    # Generate report
    report = diagnostics.generate_diagnostic_report()
    
    logger.info("\n" + "="*70)
    logger.info("🎯 ROOT CAUSE INVESTIGATION COMPLETE")
    logger.info("="*70)
    
    if root_causes:
        logger.warning(f"⚠️ {len(root_causes)} root causes identified")
        logger.info(f"💡 {len(recommendations)} recommendations provided")
        return 1
    else:
        logger.info("✅ No critical issues found - system appears healthy")
        return 0

if __name__ == '__main__':
    exit(main())