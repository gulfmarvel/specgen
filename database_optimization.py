#!/usr/bin/env python3
"""
Database Optimization for SpecGen
Handles pagination, indexing, and performance optimization for large datasets
"""

import json
import logging
from typing import Dict, List, Any
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseOptimizer:
    """Database optimization and configuration manager"""
    
    def __init__(self):
        self.estimated_records = {
            'panels': 19,
            'paragraphs': 17591,  # From our analysis
            'questions': 150,     # Estimated
            'projects': 10000,    # Future growth
            'templates': 50,      # Estimated
            'media_assets': 500,  # Estimated
        }
        
    def generate_postgres_config(self) -> Dict[str, Any]:
        """Generate optimized PostgreSQL configuration"""
        
        # Calculate memory settings based on available resources
        # Assuming 8GB RAM available for database
        total_memory_gb = 8
        
        config = {
            'postgresql_conf': {
                # Memory settings
                'shared_buffers': f'{int(total_memory_gb * 0.25)}GB',  # 25% of RAM
                'effective_cache_size': f'{int(total_memory_gb * 0.75)}GB',  # 75% of RAM
                'work_mem': '256MB',  # For sorting and joins
                'maintenance_work_mem': '1GB',  # For maintenance operations
                
                # Connection settings
                'max_connections': 200,
                'max_prepared_transactions': 100,
                
                # Write performance
                'wal_buffers': '64MB',
                'checkpoint_completion_target': 0.9,
                'checkpoint_timeout': '15min',
                'max_wal_size': '4GB',
                'min_wal_size': '1GB',
                
                # Query performance
                'random_page_cost': 1.1,  # For SSD
                'effective_io_concurrency': 200,  # For SSD
                'default_statistics_target': 1000,  # Higher for better query plans
                
                # Logging for optimization
                'log_statement': 'all',
                'log_duration': 'on',
                'log_min_duration_statement': '1000ms',  # Log slow queries
                
                # Full text search
                'default_text_search_config': 'pg_catalog.english'
            }
        }
        
        return config
    
    def generate_directus_schema(self) -> Dict[str, Any]:
        """Generate optimized Directus schema with proper indexing"""
        
        schema = {
            'collections': {
                'panels': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'panel_id': {'type': 'string', 'unique': True, 'indexed': True},
                        'name': {'type': 'string', 'required': True, 'indexed': True},
                        'filename': {'type': 'string', 'indexed': True},
                        'description': {'type': 'text', 'full_text_search': True},
                        'picture': {'type': 'string'},
                        'capacity': {'type': 'string', 'indexed': True},
                        'when_to_choose': {'type': 'text', 'full_text_search': True},
                        'datasheet_url': {'type': 'string'},
                        'version': {'type': 'string', 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['panel_id'], 'unique': True},
                        {'fields': ['name']},
                        {'fields': ['version', 'created_at']},
                        {'fields': ['description'], 'type': 'gin'}  # Full-text search
                    ]
                },
                
                'paragraphs': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'paragraph_id': {'type': 'string', 'required': True, 'indexed': True},
                        'panel_id': {'type': 'uuid', 'relation': 'panels', 'indexed': True},
                        'level': {'type': 'integer', 'default': 1, 'indexed': True},
                        'style_name': {'type': 'string', 'indexed': True},
                        'content': {'type': 'text', 'full_text_search': True},
                        'selected_by_default': {'type': 'boolean', 'default': False, 'indexed': True},
                        'order': {'type': 'integer', 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['panel_id', 'paragraph_id'], 'unique': True},
                        {'fields': ['panel_id', 'level', 'order']},
                        {'fields': ['style_name']},
                        {'fields': ['selected_by_default']},
                        {'fields': ['content'], 'type': 'gin'},  # Full-text search
                        {'fields': ['level', 'order']},  # Hierarchical queries
                    ],
                    'partitioning': {
                        'type': 'range',
                        'key': 'panel_id',
                        'comment': 'Partition by panel for better performance'
                    }
                },
                
                'projects': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'name': {'type': 'string', 'required': True, 'indexed': True},
                        'project_number': {'type': 'string', 'indexed': True},
                        'project_date': {'type': 'date', 'indexed': True},
                        'engineer': {'type': 'string', 'indexed': True},
                        'contact': {'type': 'string'},
                        'phone': {'type': 'string'},
                        'email': {'type': 'string', 'indexed': True},
                        'address1': {'type': 'string'},
                        'address2': {'type': 'string'},
                        'city': {'type': 'string', 'indexed': True},
                        'state': {'type': 'string', 'indexed': True},
                        'zip': {'type': 'string'},
                        'country': {'type': 'string', 'indexed': True},
                        'spec_title': {'type': 'string'},
                        'header': {'type': 'text'},
                        'footer': {'type': 'text'},
                        'selected_panel': {'type': 'uuid', 'relation': 'panels', 'indexed': True},
                        'user': {'type': 'uuid', 'relation': 'directus_users', 'indexed': True},
                        'status': {'type': 'string', 'default': 'draft', 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['user', 'created_at']},
                        {'fields': ['selected_panel']},
                        {'fields': ['status', 'updated_at']},
                        {'fields': ['project_date', 'engineer']},
                        {'fields': ['city', 'state', 'country']}
                    ]
                },
                
                'questions': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'question_id': {'type': 'string', 'required': True, 'indexed': True},
                        'panel_id': {'type': 'uuid', 'relation': 'panels', 'indexed': True},
                        'question_name': {'type': 'string', 'indexed': True},
                        'description': {'type': 'text', 'full_text_search': True},
                        'picture': {'type': 'string'},
                        'when_to_choose': {'type': 'text', 'full_text_search': True},
                        'datasheet_url': {'type': 'string'},
                        'related_paragraphs': {'type': 'text'},
                        'selected_by_default': {'type': 'boolean', 'default': False, 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['panel_id', 'question_id'], 'unique': True},
                        {'fields': ['selected_by_default']},
                        {'fields': ['description'], 'type': 'gin'}
                    ]
                },
                
                'project_selections': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'project_id': {'type': 'uuid', 'relation': 'projects', 'indexed': True},
                        'question_id': {'type': 'uuid', 'relation': 'questions', 'indexed': True},
                        'selected': {'type': 'boolean', 'default': False, 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['project_id', 'question_id'], 'unique': True},
                        {'fields': ['project_id', 'selected']},
                        {'fields': ['question_id', 'selected']}
                    ]
                },
                
                'project_paragraphs': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'project_id': {'type': 'uuid', 'relation': 'projects', 'indexed': True},
                        'paragraph_id': {'type': 'uuid', 'relation': 'paragraphs', 'indexed': True},
                        'selected': {'type': 'boolean', 'default': False, 'indexed': True},
                        'custom_content': {'type': 'text'},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['project_id', 'paragraph_id'], 'unique': True},
                        {'fields': ['project_id', 'selected']},
                        {'fields': ['paragraph_id', 'selected']}
                    ]
                },
                
                'templates': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'name': {'type': 'string', 'required': True, 'indexed': True},
                        'version': {'type': 'string', 'indexed': True},
                        'file_path': {'type': 'string'},
                        'template_data': {'type': 'json'},
                        'is_active': {'type': 'boolean', 'default': True, 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['name', 'version'], 'unique': True},
                        {'fields': ['is_active', 'updated_at']}
                    ]
                },
                
                'media_assets': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'filename': {'type': 'string', 'required': True, 'indexed': True},
                        'original_name': {'type': 'string'},
                        'file_type': {'type': 'string', 'indexed': True},
                        'file_size': {'type': 'integer', 'indexed': True},
                        'mime_type': {'type': 'string', 'indexed': True},
                        'storage_path': {'type': 'string'},
                        'panel_id': {'type': 'uuid', 'relation': 'panels', 'indexed': True},
                        'asset_type': {'type': 'string', 'indexed': True},  # 'image', 'datasheet', 'diagram'
                        'metadata': {'type': 'json'},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['panel_id', 'asset_type']},
                        {'fields': ['file_type', 'mime_type']},
                        {'fields': ['filename'], 'unique': True}
                    ]
                },
                
                'user_sessions': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'user_id': {'type': 'uuid', 'relation': 'directus_users', 'indexed': True},
                        'project_id': {'type': 'uuid', 'relation': 'projects', 'indexed': True},
                        'current_step': {'type': 'integer', 'default': 1, 'indexed': True},
                        'session_data': {'type': 'json'},
                        'expires_at': {'type': 'timestamp', 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True},
                        'updated_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['user_id', 'project_id'], 'unique': True},
                        {'fields': ['expires_at']}  # For cleanup
                    ]
                },
                
                'system_updates': {
                    'fields': {
                        'id': {'type': 'uuid', 'primary_key': True},
                        'update_type': {'type': 'string', 'indexed': True},  # 'template', 'panel', 'content'
                        'version': {'type': 'string', 'indexed': True},
                        'description': {'type': 'text'},
                        'update_data': {'type': 'json'},
                        'applied_at': {'type': 'timestamp', 'indexed': True},
                        'created_at': {'type': 'timestamp', 'indexed': True}
                    },
                    'indexes': [
                        {'fields': ['update_type', 'version']},
                        {'fields': ['applied_at']}
                    ]
                }
            }
        }
        
        return schema
    
    def generate_pagination_config(self) -> Dict[str, Any]:
        """Generate pagination configuration for large datasets"""
        
        config = {
            'default_page_sizes': {
                'panels': 20,
                'paragraphs': 50,  # Larger for batch operations
                'projects': 25,
                'questions': 30,
                'media_assets': 24,  # Good for grid layouts
                'templates': 20,
                'user_sessions': 50,
                'system_updates': 25
            },
            
            'max_page_sizes': {
                'panels': 100,
                'paragraphs': 500,  # Allow larger batches for imports
                'projects': 100,
                'questions': 200,
                'media_assets': 100,
                'templates': 50,
                'user_sessions': 200,
                'system_updates': 100
            },
            
            'search_configurations': {
                'full_text_search_collections': [
                    'paragraphs',
                    'questions', 
                    'panels'
                ],
                'search_fields': {
                    'paragraphs': ['content', 'style_name'],
                    'questions': ['description', 'question_name', 'when_to_choose'],
                    'panels': ['description', 'name', 'when_to_choose']
                }
            }
        }
        
        return config
    
    def save_configurations(self) -> Dict[str, str]:
        """Save all configuration files"""
        
        configs = {
            'postgres': self.generate_postgres_config(),
            'directus_schema': self.generate_directus_schema(),
            'pagination': self.generate_pagination_config()
        }
        
        file_paths = {}
        
        for config_name, config_data in configs.items():
            file_path = f'/root/specgen/configs/{config_name}_config.json'
            Path(file_path).parent.mkdir(exist_ok=True)
            
            with open(file_path, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            file_paths[config_name] = file_path
            logger.info(f"Saved {config_name} configuration: {file_path}")
        
        return file_paths

def main():
    """Generate database optimization configurations"""
    logger.info("🔧 GENERATING DATABASE OPTIMIZATION CONFIGURATIONS")
    logger.info("="*60)
    
    optimizer = DatabaseOptimizer()
    
    # Log estimated record counts
    logger.info("📊 Estimated Record Counts:")
    for collection, count in optimizer.estimated_records.items():
        logger.info(f"   {collection}: {count:,}")
    
    # Generate and save configurations
    file_paths = optimizer.save_configurations()
    
    logger.info(f"\n✅ Database optimization configurations generated:")
    for config_name, file_path in file_paths.items():
        logger.info(f"   {config_name}: {file_path}")
    
    logger.info(f"\n🎯 Key Optimizations Applied:")
    logger.info("   - Proper indexing for all query patterns")
    logger.info("   - Full-text search for content fields")
    logger.info("   - Partitioning for large collections (paragraphs)")
    logger.info("   - Optimized pagination settings")
    logger.info("   - PostgreSQL performance tuning")
    logger.info("   - Relationship constraints and foreign keys")
    
    return file_paths

if __name__ == '__main__':
    main()