#!/usr/bin/env python3
"""
FastAPI Service for Data Migration Pipeline

This module provides a REST API interface for the data migration pipeline,
allowing it to be used as a backend service.
"""

import asyncio
import os
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
import uvicorn

from core.logging_config import logger
from core.config import config
from pipeline_runner import DataMigrationPipeline

# Initialize FastAPI app
app = FastAPI(
    title="Data Migration Pipeline API",
    description="Intelligent schema mapping and data migration service",
    version="1.0.0"
)

# In-memory storage for pipeline status (in production, use Redis or database)
pipeline_status = {}

class PipelineRequest(BaseModel):
    """Request model for pipeline execution"""
    destination_schema: Dict[str, Any]
    skip_human_review: bool = False
    dry_run: bool = False
    confidence_threshold: Optional[float] = None

class PipelineStatus(BaseModel):
    """Response model for pipeline status"""
    pipeline_id: str
    status: str
    created_at: str
    completed_at: Optional[str] = None
    stages: Dict[str, Any] = {}
    error: Optional[str] = None

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "Data Migration Pipeline API",
        "status": "healthy",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    from core.config import config
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "configuration": {
            "azure_openai_configured": bool(config.AZURE_OPENAI_API_KEY and config.AZURE_OPENAI_ENDPOINT),
            "database_url": config.DATABASE_URL,
            "confidence_threshold": config.CONFIDENCE_THRESHOLD
        }
    }
    
    if not config.validate():
        health_status["status"] = "degraded"
        health_status["warnings"] = ["Azure OpenAI configuration incomplete"]
    
    return health_status

@app.post("/pipeline/start", response_model=Dict[str, Any])
async def start_pipeline(
    background_tasks: BackgroundTasks,
    excel_file: UploadFile = File(...),
    request: PipelineRequest = None
):
    """
    Start a new data migration pipeline
    
    Args:
        excel_file: Source Excel file
        request: Pipeline configuration
    
    Returns:
        Pipeline ID and initial status
    """
    try:
        # Validate file
        if not excel_file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="File must be an Excel file (.xlsx or .xls)")
        
        # Generate pipeline ID
        pipeline_id = f"api_pipeline_{uuid.uuid4().hex[:8]}"
        
        # Save uploaded file
        upload_dir = Path("uploads")
        upload_dir.mkdir(exist_ok=True)
        
        file_path = upload_dir / f"{pipeline_id}_{excel_file.filename}"
        
        with open(file_path, "wb") as f:
            content = await excel_file.read()
            f.write(content)
        
        # Initialize pipeline status
        pipeline_status[pipeline_id] = {
            "pipeline_id": pipeline_id,
            "status": "queued",
            "created_at": datetime.utcnow().isoformat(),
            "file_path": str(file_path),
            "request": request.dict() if request else {}
        }
        
        # Start pipeline in background
        background_tasks.add_task(
            run_pipeline_background,
            pipeline_id,
            str(file_path),
            request
        )
        
        logger.info(f"Started pipeline {pipeline_id}")
        
        return {
            "pipeline_id": pipeline_id,
            "status": "queued",
            "message": "Pipeline started successfully"
        }
        
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/pipeline/{pipeline_id}/status", response_model=PipelineStatus)
async def get_pipeline_status(pipeline_id: str):
    """Get the status of a specific pipeline"""
    
    if pipeline_id not in pipeline_status:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    
    return PipelineStatus(**pipeline_status[pipeline_id])

@app.get("/pipeline/{pipeline_id}/results")
async def get_pipeline_results(pipeline_id: str):
    """Get the full results of a completed pipeline"""
    
    if pipeline_id not in pipeline_status:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    
    status = pipeline_status[pipeline_id]
    
    if status["status"] not in ["completed", "completed_with_errors"]:
        raise HTTPException(status_code=400, detail="Pipeline not yet completed")
    
    # Try to find results file
    results_file = Path(config.MAPPINGS_DIR) / f"pipeline_results_{pipeline_id}.json"
    
    if results_file.exists():
        return FileResponse(
            path=str(results_file),
            filename=f"pipeline_results_{pipeline_id}.json",
            media_type="application/json"
        )
    else:
        return JSONResponse(content=status)

@app.get("/pipeline/{pipeline_id}/mappings")
async def get_pipeline_mappings(pipeline_id: str):
    """Get the approved mappings from a pipeline"""
    
    if pipeline_id not in pipeline_status:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    
    # Try to find mappings file
    mappings_file = Path(config.MAPPINGS_DIR) / f"approved_mappings_{pipeline_id}.json"
    
    if mappings_file.exists():
        return FileResponse(
            path=str(mappings_file),
            filename=f"approved_mappings_{pipeline_id}.json",
            media_type="application/json"
        )
    else:
        raise HTTPException(status_code=404, detail="Mappings file not found")

@app.get("/pipelines")
async def list_pipelines():
    """List all pipelines"""
    
    pipelines = []
    for pipeline_id, status in pipeline_status.items():
        pipelines.append({
            "pipeline_id": pipeline_id,
            "status": status["status"],
            "created_at": status["created_at"],
            "completed_at": status.get("completed_at")
        })
    
    return {"pipelines": pipelines}

@app.delete("/pipeline/{pipeline_id}")
async def delete_pipeline(pipeline_id: str):
    """Delete a pipeline and its associated files"""
    
    if pipeline_id not in pipeline_status:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    
    try:
        status = pipeline_status[pipeline_id]
        
        # Delete uploaded file
        if "file_path" in status:
            file_path = Path(status["file_path"])
            if file_path.exists():
                file_path.unlink()
        
        # Delete generated files
        mappings_dir = Path(config.MAPPINGS_DIR)
        for file_pattern in [
            f"*{pipeline_id}.json",
            f"pipeline_results_{pipeline_id}.json",
            f"approved_mappings_{pipeline_id}.json"
        ]:
            for file_path in mappings_dir.glob(file_pattern):
                file_path.unlink()
        
        # Remove from status
        del pipeline_status[pipeline_id]
        
        logger.info(f"Deleted pipeline {pipeline_id}")
        
        return {"message": f"Pipeline {pipeline_id} deleted successfully"}
        
    except Exception as e:
        logger.error(f"Error deleting pipeline {pipeline_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def run_pipeline_background(pipeline_id: str, file_path: str, request: PipelineRequest):
    """Run pipeline in background task"""
    
    try:
        # Update status
        pipeline_status[pipeline_id]["status"] = "running"
        
        # Create destination schema file
        schema_file = Path("temp_schemas") / f"schema_{pipeline_id}.json"
        schema_file.parent.mkdir(exist_ok=True)
        
        import json
        with open(schema_file, 'w') as f:
            json.dump(request.destination_schema, f, indent=2)
        
        # Run pipeline
        pipeline = DataMigrationPipeline()
        results = await pipeline.run_complete_pipeline(
            excel_file_path=file_path,
            destination_schema_source=str(schema_file),
            skip_human_review=request.skip_human_review,
            dry_run=request.dry_run
        )
        
        # Update status with results
        pipeline_status[pipeline_id].update({
            "status": results["status"],
            "completed_at": results["completed_at"],
            "stages": results["stages"]
        })
        
        logger.info(f"Pipeline {pipeline_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Pipeline {pipeline_id} failed: {e}")
        pipeline_status[pipeline_id].update({
            "status": "failed",
            "completed_at": datetime.utcnow().isoformat(),
            "error": str(e)
        })
    
    finally:
        # Cleanup temp schema file
        if 'schema_file' in locals() and schema_file.exists():
            schema_file.unlink()

# API Documentation endpoints
@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """Custom API documentation"""
    return app.openapi()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Data Migration Pipeline API Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    
    args = parser.parse_args()
    
    logger.info(f"Starting Data Migration Pipeline API on {args.host}:{args.port}")
    
    uvicorn.run(
        "api_service:app",
        host=args.host,
        port=args.port,
        reload=args.reload
    )
