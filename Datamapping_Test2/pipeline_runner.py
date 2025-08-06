#!/usr/bin/env python3
"""
Data Migration Pipeline Runner

This script orchestrates the complete end-to-end data migration process
using the modular agent architecture.
"""

import asyncio
import argparse
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from core.config import config
from core.logging_config import logger
from core.database import db_manager

from agents.schema_ingestion_agent import SchemaIngestionAgent
from agents.candidate_matcher_agent import CandidateMatcherAgent
from agents.column_grouper_agent import ColumnGrouperAgent
from agents.mapping_agent import MappingAgent
from agents.one_to_many_mapping_agent import OneToManyMappingAgent
from agents.human_review_agent import HumanReviewAgent
from agents.migration_executor_agent import MigrationExecutorAgent

class DataMigrationPipeline:
    """Main pipeline orchestrator for data migration"""
    
    def __init__(self):
        self.pipeline_id = f"pipeline_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.results = {
            "pipeline_id": self.pipeline_id,
            "started_at": datetime.utcnow().isoformat(),
            "completed_at": None,
            "status": "initialized",
            "stages": {}
        }
        
        # Initialize agents
        self.schema_agent = SchemaIngestionAgent()
        self.matcher_agent = CandidateMatcherAgent()
        self.grouper_agent = ColumnGrouperAgent()
        self.mapping_agent = MappingAgent()
        self.one_to_many_agent = OneToManyMappingAgent()
        self.review_agent = HumanReviewAgent()
        self.executor_agent = MigrationExecutorAgent()
    
    async def run_complete_pipeline(self, 
                                  excel_file_path: str,
                                  destination_schema_path = None,
                                  skip_human_review: bool = False,
                                  dry_run: bool = False,
                                  table_descriptions: Dict[str, str] = None) -> Dict[str, Any]:
        """
        Run the complete data migration pipeline
        
        Args:
            excel_file_path: Path to the source Excel file
            destination_schema_path: Path to JSON schema file (optional if using cached schema)
            skip_human_review: Whether to skip human review for low-confidence mappings
            dry_run: Whether to run in dry-run mode (no actual data insertion)
            table_descriptions: Optional descriptions for source tables to improve mapping
        
        Returns:
            Complete pipeline results
        """
        try:
            logger.info(f"Starting complete pipeline {self.pipeline_id}")
            logger.info(f"Source: {excel_file_path}")
            logger.info(f"Destination: {destination_schema_path or 'Using cached schema'}")
            
            # Store table descriptions for use in mapping
            if table_descriptions:
                self.table_descriptions = table_descriptions
                logger.info(f"Using table descriptions for {len(table_descriptions)} tables")            # Validate configuration
            if not config.validate():
                raise ValueError("Invalid configuration. Please check your environment variables.")
            
            # Create output directories
            self._setup_directories()
            
            # Stage 1: Schema Ingestion
            logger.info("=== Stage 1: Schema Ingestion ===")
            schemas = await self._run_schema_ingestion(excel_file_path, destination_schema_path)
            
            # Stage 2: Candidate Matching
            logger.info("=== Stage 2: Candidate Matching ===")
            candidates = await self._run_candidate_matching(schemas)
            
            # Stage 3: Individual Column Mapping (skip grouping)
            logger.info("=== Stage 3: Individual Column Mapping ===")
            mappings = await self._run_one_to_many_mapping(schemas["source_schema"], candidates, schemas["destination_schema"])
            
            # Stage 4: Human Review (optional)
            if not skip_human_review:
                logger.info("=== Stage 4: Human Review ===")
                approved_mappings = await self._run_human_review(mappings)
            else:
                logger.info("=== Stage 4: Skipping Human Review ===")
                approved_mappings = [m for m in mappings if m.get('confidence', 0) >= config.CONFIDENCE_THRESHOLD]
                logger.info(f"Auto-approved {len(approved_mappings)} high-confidence mappings")
            
            # Stage 5: Data Migration
            logger.info("=== Stage 5: Data Migration ===")
            migration_results = await self._run_data_migration(excel_file_path, approved_mappings, dry_run)
            
            # Finalize pipeline
            await self._finalize_pipeline(migration_results)
            
            logger.info(f"Pipeline {self.pipeline_id} completed successfully")
            return self.results
            
        except Exception as e:
            logger.error(f"Pipeline {self.pipeline_id} failed: {e}")
            self.results["status"] = "failed"
            self.results["error"] = str(e)
            self.results["completed_at"] = datetime.utcnow().isoformat()
            raise
    
    async def _run_schema_ingestion(self, excel_path: str, dest_schema_source) -> Dict[str, Any]:
        """Run schema ingestion stage"""
        try:
            # Ingest source schema
            source_schema = await self.schema_agent.ingest_excel_schema(excel_path)
            
            # Ingest destination schema
            if dest_schema_source is None:
                # Use cached schema from database
                logger.info("No destination schema provided, using cached database schema")
                cached_data = await self.schema_agent.get_destination_schema_cached()
                
                # Extract the actual destination schema from cached data
                if isinstance(cached_data, dict) and 'destination_schema' in cached_data:
                    dest_schema = cached_data['destination_schema']
                    logger.info(f"Extracted destination schema with {len(dest_schema)} tables from cache")
                elif isinstance(cached_data, dict):
                    # If it's already a flat schema dict
                    dest_schema = cached_data
                    logger.info(f"Using cached schema with {len(dest_schema)} tables")
                else:
                    logger.error(f"Unexpected cached schema format: {type(cached_data)}")
                    raise ValueError(f"Invalid cached schema format: {type(cached_data)}")
            else:
                # Use provided schema source (could be dict, file path, or connection string)
                dest_schema = await self.schema_agent.ingest_destination_schema(dest_schema_source)
            
            schemas = {
                "source_schema": source_schema,
                "destination_schema": dest_schema
            }
            
            # Save schemas
            schema_output_path = f"{config.MAPPINGS_DIR}/schemas_{self.pipeline_id}.json"
            self.schema_agent.save_schema(schema_output_path)
            
            self.results["stages"]["schema_ingestion"] = {
                "status": "completed",
                "source_tables": len(source_schema),
                "destination_tables": len(dest_schema),
                "output_file": schema_output_path
            }
            
            logger.info(f"Schema ingestion completed: {len(source_schema)} source tables, {len(dest_schema)} destination tables")
            return schemas
            
        except Exception as e:
            self.results["stages"]["schema_ingestion"] = {"status": "failed", "error": str(e)}
            raise
    
    async def _run_candidate_matching(self, schemas: Dict[str, Any]) -> Dict[str, List[str]]:
        """Run candidate matching stage"""
        try:
            # Pass table descriptions if available
            source_descriptions = getattr(self, 'table_descriptions', {})
            
            candidates = await self.matcher_agent.find_candidate_tables(
                schemas["source_schema"],
                schemas["destination_schema"],
                source_table_descriptions=source_descriptions
            )
            
            # Save candidates
            candidates_output_path = f"{config.MAPPINGS_DIR}/candidates_{self.pipeline_id}.json"
            os.makedirs(os.path.dirname(candidates_output_path), exist_ok=True)
            
            with open(candidates_output_path, 'w') as f:
                json.dump(candidates, f, indent=2)
            
            total_candidates = sum(len(cands) for cands in candidates.values())
            
            self.results["stages"]["candidate_matching"] = {
                "status": "completed",
                "total_candidate_pairs": total_candidates,
                "output_file": candidates_output_path
            }
            
            logger.info(f"Candidate matching completed: {total_candidates} total candidate pairs")
            return candidates
            
        except Exception as e:
            self.results["stages"]["candidate_matching"] = {"status": "failed", "error": str(e)}
            raise
    
    async def _run_column_grouping(self, source_schema: Dict[str, Dict[str, str]]) -> Dict[str, List[List[str]]]:
        """Run column grouping stage"""
        try:
            column_groups = {}
            
            for table_name, table_schema in source_schema.items():
                groups = await self.grouper_agent.group_columns(table_name, table_schema)
                column_groups[table_name] = groups
            
            # Save column groups
            groups_output_path = f"{config.MAPPINGS_DIR}/column_groups_{self.pipeline_id}.json"
            os.makedirs(os.path.dirname(groups_output_path), exist_ok=True)
            
            with open(groups_output_path, 'w') as f:
                json.dump(column_groups, f, indent=2)
            
            total_groups = sum(len(groups) for groups in column_groups.values())
            
            self.results["stages"]["column_grouping"] = {
                "status": "completed",
                "total_column_groups": total_groups,
                "output_file": groups_output_path
            }
            
            logger.info(f"Column grouping completed: {total_groups} total column groups")
            return column_groups
            
        except Exception as e:
            self.results["stages"]["column_grouping"] = {"status": "failed", "error": str(e)}
            raise
    
    async def _run_mapping_generation(self, 
                                    column_groups: Dict[str, List[List[str]]],
                                    candidates: Dict[str, List[str]],
                                    dest_schema: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
        """Run AI mapping generation stage"""
        try:
            mapping_requests = []
            
            # Create mapping requests for each column group
            for source_table, groups in column_groups.items():
                candidate_tables = candidates.get(source_table, [])
                
                if not candidate_tables:
                    logger.warning(f"No candidates found for table {source_table}")
                    continue
                
                # Filter destination schema to only include candidate tables
                candidate_dest_tables = {
                    table: schema for table, schema in dest_schema.items()
                    if table in candidate_tables
                }
                
                for group in groups:
                    if group:  # Skip empty groups
                        mapping_requests.append({
                            "source_table": source_table,
                            "column_group": group,
                            "candidate_dest_tables": candidate_dest_tables
                        })
            
            logger.info(f"Generated {len(mapping_requests)} mapping requests")
            
            # Process mapping requests
            mappings = await self.mapping_agent.batch_generate_mappings(mapping_requests)
            
            # Save mappings
            mappings_output_path = f"{config.MAPPINGS_DIR}/ai_mappings_{self.pipeline_id}.json"
            os.makedirs(os.path.dirname(mappings_output_path), exist_ok=True)
            
            with open(mappings_output_path, 'w') as f:
                json.dump(mappings, f, indent=2)
            
            # Calculate statistics
            high_confidence = len([m for m in mappings if m.get('confidence', 0) >= config.CONFIDENCE_THRESHOLD])
            avg_confidence = sum(m.get('confidence', 0) for m in mappings) / len(mappings) if mappings else 0
            
            self.results["stages"]["mapping_generation"] = {
                "status": "completed",
                "total_mappings": len(mappings),
                "high_confidence_mappings": high_confidence,
                "average_confidence": round(avg_confidence, 3),
                "output_file": mappings_output_path
            }
            
            logger.info(f"Mapping generation completed: {len(mappings)} mappings, {high_confidence} high-confidence")
            return mappings
            
        except Exception as e:
            self.results["stages"]["mapping_generation"] = {"status": "failed", "error": str(e)}
            raise

    async def _run_one_to_many_mapping(self, 
                                     source_schema: Dict[str, Dict[str, str]],
                                     candidates: Dict[str, List[str]],
                                     dest_schema: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
        """Run one-to-many mapping where single source columns can map to multiple destinations"""
        try:
            logger.info("Starting one-to-many mapping stage...")
            
            # Use the one-to-many mapping agent
            mappings = await self.one_to_many_agent.generate_one_to_many_mappings(
                source_schema, dest_schema, candidates
            )
            
            # Save mappings
            mappings_output_path = f"{config.MAPPINGS_DIR}/one_to_many_mappings_{self.pipeline_id}.json"
            os.makedirs(os.path.dirname(mappings_output_path), exist_ok=True)
            
            with open(mappings_output_path, 'w') as f:
                json.dump(mappings, f, indent=2)
            
            # Calculate statistics
            high_confidence = len([m for m in mappings if m.get('confidence', 0) >= config.CONFIDENCE_THRESHOLD])
            avg_confidence = sum(m.get('confidence', 0) for m in mappings) / len(mappings) if mappings else 0
            
            # Group mappings by source column to show one-to-many relationships
            source_column_stats = {}
            for mapping in mappings:
                source_cols = mapping.get('source_columns', [])
                for col in source_cols:
                    if col not in source_column_stats:
                        source_column_stats[col] = 0
                    source_column_stats[col] += 1
            
            one_to_many_count = len([col for col, count in source_column_stats.items() if count > 1])
            
            self.results["stages"]["one_to_many_mapping"] = {
                "status": "completed",
                "total_mappings": len(mappings),
                "high_confidence_mappings": high_confidence,
                "average_confidence": round(avg_confidence, 3),
                "one_to_many_columns": one_to_many_count,
                "source_column_stats": source_column_stats,
                "output_file": mappings_output_path
            }
            
            logger.info(f"One-to-many mapping completed: {len(mappings)} mappings, {one_to_many_count} columns with multiple destinations")
            return mappings
            
        except Exception as e:
            self.results["stages"]["one_to_many_mapping"] = {"status": "failed", "error": str(e)}
            raise

    async def _run_human_review(self, mappings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run human review stage"""
        try:
            # Load existing review state
            self.review_agent.load_review_state()
            
            # Queue mappings for review
            review_needed = await self.review_agent.queue_for_review(mappings)
            
            if review_needed:
                logger.info(f"{len(review_needed)} mappings need human review")
                
                # Start review interface
                review_script = self.review_agent.start_review_interface()
                
                print(f"\n{'='*60}")
                print("HUMAN REVIEW REQUIRED")
                print(f"{'='*60}")
                print(f"Found {len(review_needed)} mappings that need human review.")
                print(f"To start the review interface, run:")
                print(f"  streamlit run {review_script}")
                print(f"")
                print(f"Alternatively, for command-line review, press Enter to continue...")
                
                # Wait for user input
                choice = input("\nPress Enter for command-line review, or 'q' to quit: ").strip().lower()
                
                if choice == 'q':
                    logger.info("User chose to quit. Pipeline stopped.")
                    self.results["status"] = "stopped_for_review"
                    return []
                
                # Run command-line review
                approved = await self.review_agent.process_command_line_review(review_needed)
                
            else:
                logger.info("No mappings need review - all are high confidence")
                approved = []
            
            # Get all approved mappings
            all_approved = self.review_agent.get_approved_mappings()
            
            # Export approved mappings
            approved_output_path = f"{config.MAPPINGS_DIR}/approved_mappings_{self.pipeline_id}.json"
            self.review_agent.export_approved_mappings(approved_output_path)
            
            # Get statistics
            stats = self.review_agent.get_review_statistics()
            
            self.results["stages"]["human_review"] = {
                "status": "completed",
                "review_statistics": stats,
                "output_file": approved_output_path
            }
            
            logger.info(f"Human review completed: {len(all_approved)} total approved mappings")
            return all_approved
            
        except Exception as e:
            self.results["stages"]["human_review"] = {"status": "failed", "error": str(e)}
            raise
    
    async def _run_data_migration(self, 
                                excel_path: str,
                                approved_mappings: List[Dict[str, Any]],
                                dry_run: bool) -> Dict[str, Any]:
        """Run data migration stage"""
        try:
            if not approved_mappings:
                logger.warning("No approved mappings found - skipping data migration")
                return {"status": "skipped", "reason": "no_approved_mappings"}
            
            # Execute migration
            migration_results = await self.executor_agent.execute_migration(
                excel_path, approved_mappings, dry_run
            )
            
            # Export results
            results_output_path = f"{config.MAPPINGS_DIR}/migration_results_{self.pipeline_id}.json"
            self.executor_agent.export_migration_results(migration_results, results_output_path)
            
            self.results["stages"]["data_migration"] = {
                "status": "completed",
                "migration_results": migration_results,
                "output_file": results_output_path
            }
            
            logger.info(f"Data migration completed: {migration_results['total_records_processed']} records processed")
            return migration_results
            
        except Exception as e:
            self.results["stages"]["data_migration"] = {"status": "failed", "error": str(e)}
            raise
    
    async def _finalize_pipeline(self, migration_results: Dict[str, Any]):
        """Finalize pipeline and save results"""
        try:
            self.results["status"] = "completed"
            self.results["completed_at"] = datetime.utcnow().isoformat()
            
            # Save complete pipeline results
            pipeline_output_path = f"{config.MAPPINGS_DIR}/pipeline_results_{self.pipeline_id}.json"
            os.makedirs(os.path.dirname(pipeline_output_path), exist_ok=True)
            
            with open(pipeline_output_path, 'w') as f:
                json.dump(self.results, f, indent=2, default=str)
            
            logger.info(f"Pipeline results saved to: {pipeline_output_path}")
            
        except Exception as e:
            logger.error(f"Error finalizing pipeline: {e}")
            raise
    
    def _setup_directories(self):
        """Create necessary directories"""
        for directory in [config.LOGS_DIR, config.MAPPINGS_DIR, config.DATA_DIR]:
            os.makedirs(directory, exist_ok=True)

async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Data Migration Pipeline")
    parser.add_argument("--excel", required=True, help="Path to source Excel file")
    parser.add_argument("--dest-schema", required=True, help="Path to destination schema JSON or database URL")
    parser.add_argument("--skip-review", action="store_true", help="Skip human review")
    parser.add_argument("--dry-run", action="store_true", help="Run in dry-run mode")
    parser.add_argument("--init-db", action="store_true", help="Initialize database tables")
    
    args = parser.parse_args()
    
    try:
        # Initialize database if requested
        if args.init_db:
            logger.info("Initializing database tables...")
            db_manager.create_tables()
            logger.info("Database initialized successfully")
        
        # Validate files
        if not os.path.exists(args.excel):
            raise FileNotFoundError(f"Excel file not found: {args.excel}")
        
        if args.dest_schema.endswith('.json') and not os.path.exists(args.dest_schema):
            raise FileNotFoundError(f"Destination schema file not found: {args.dest_schema}")
        
        # Run pipeline
        pipeline = DataMigrationPipeline()
        results = await pipeline.run_complete_pipeline(
            excel_file_path=args.excel,
            destination_schema_path=args.dest_schema,
            skip_human_review=args.skip_review,
            dry_run=args.dry_run
        )
        
        print(f"\n{'='*60}")
        print("PIPELINE COMPLETED SUCCESSFULLY")
        print(f"{'='*60}")
        print(f"Pipeline ID: {results['pipeline_id']}")
        print(f"Status: {results['status']}")
        
        for stage, stage_results in results['stages'].items():
            print(f"\n{stage.replace('_', ' ').title()}:")
            print(f"  Status: {stage_results['status']}")
            if 'output_file' in stage_results:
                print(f"  Output: {stage_results['output_file']}")
        
        if 'data_migration' in results['stages']:
            migration = results['stages']['data_migration']['migration_results']
            print(f"\nMigration Summary:")
            print(f"  Records Processed: {migration.get('total_records_processed', 0)}")
            print(f"  Records Failed: {migration.get('total_records_failed', 0)}")
            print(f"  Tables Processed: {migration.get('tables_processed', 0)}")
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        print(f"\nPipeline failed: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(asyncio.run(main()))
