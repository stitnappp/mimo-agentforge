"""
AgentForge Dashboard - Real-time analysis monitoring and reporting.
Built with FastAPI + Jinja2 templates.
"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

app = FastAPI(title="AgentForge Dashboard", version="1.0.0")

# Templates
templates_dir = Path(__file__).parent / "templates"
templates_dir.mkdir(exist_ok=True)
templates = Jinja2Templates(directory=str(templates_dir))

# In-memory storage for demo (would use Redis/DB in production)
analysis_store: Dict[str, Any] = {}
websocket_clients: List[WebSocket] = []


class AnalysisRequest(BaseModel):
    repo_path: str
    agents: List[str] = ["all"]


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "analyses": analysis_store,
    })


@app.get("/api/analyses")
async def list_analyses():
    """List all analyses."""
    return {"analyses": list(analysis_store.values())}


@app.get("/api/analyses/{analysis_id}")
async def get_analysis(analysis_id: str):
    """Get analysis details."""
    if analysis_id not in analysis_store:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return analysis_store[analysis_id]


@app.get("/api/stats")
async def get_stats():
    """Get aggregate statistics."""
    total_tokens = sum(a.get("total_tokens", 0) for a in analysis_store.values())
    total_analyses = len(analysis_store)
    total_findings = sum(
        a.get("summary", {}).get("total_findings", 0)
        for a in analysis_store.values()
    )
    
    return {
        "total_analyses": total_analyses,
        "total_tokens": total_tokens,
        "total_findings": total_findings,
        "avg_tokens_per_analysis": total_tokens // max(total_analyses, 1),
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates."""
    await websocket.accept()
    websocket_clients.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle incoming messages if needed
    except WebSocketDisconnect:
        websocket_clients.remove(websocket)


async def broadcast_update(data: Dict[str, Any]):
    """Broadcast update to all connected WebSocket clients."""
    for client in websocket_clients:
        try:
            await client.send_json(data)
        except:
            pass


def run_dashboard(host: str = "0.0.0.0", port: int = 8080):
    """Run the dashboard server."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_dashboard()
