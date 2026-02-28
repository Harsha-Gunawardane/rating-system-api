"""
Agent Management API - Full CRUD Operations
Matches your frontend TypeScript types
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import sqlite3
import json
import uuid

app = FastAPI(
    title="Cargo Agent Management API",
    description="CRUD operations for cargo agents",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Use shared database
DB_PATH = "cargo_system.db"


# Pydantic Models (matching your TypeScript types)

class AgentRatings(BaseModel):
    costCompetitiveness: float = Field(ge=1.0, le=5.0)
    onTimeDelivery: float = Field(ge=1.0, le=5.0)
    reliability: float = Field(ge=1.0, le=5.0)
    transparency: float = Field(ge=1.0, le=5.0)
    serviceQuality: float = Field(ge=1.0, le=5.0)
    flexibilityCommunication: float = Field(ge=1.0, le=5.0)


class AgentCreate(BaseModel):
    name: str = Field(..., min_length=1)
    country: str
    city: str
    ratings: AgentRatings
    automationEnabled: bool = False


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    ratings: Optional[AgentRatings] = None
    automationEnabled: Optional[bool] = None


class Agent(BaseModel):
    id: str
    name: str
    country: str
    city: str
    ratings: AgentRatings
    automationEnabled: bool
    createdAt: str
    lastUpdated: str


# Database Setup

def init_database():
    """Initialize SQLite database with agents table"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            country TEXT NOT NULL,
            city TEXT NOT NULL,
            cost_competitiveness REAL NOT NULL,
            on_time_delivery REAL NOT NULL,
            reliability REAL NOT NULL,
            transparency REAL NOT NULL,
            service_quality REAL NOT NULL,
            flexibility_communication REAL NOT NULL,
            automation_enabled INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            last_updated TEXT NOT NULL
        )
    """)

    # Create index for faster queries
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_agent_name ON agents(name)
    """)

    conn.commit()
    conn.close()


# Initialize database on startup
init_database()


# Helper Functions

def get_db():
    """Get database connection"""
    return sqlite3.connect(DB_PATH)


def agent_from_row(row: tuple) -> Agent:
    """Convert database row to Agent model"""
    return Agent(
        id=row[0],
        name=row[1],
        country=row[2],
        city=row[3],
        ratings=AgentRatings(
            costCompetitiveness=row[4],
            onTimeDelivery=row[5],
            reliability=row[6],
            transparency=row[7],
            serviceQuality=row[8],
            flexibilityCommunication=row[9]
        ),
        automationEnabled=bool(row[10]),
        createdAt=row[11],
        lastUpdated=row[12]
    )


# API Endpoints

@app.get("/")
async def root():
    """API health check"""
    return {
        "status": "running",
        "message": "Cargo Agent Management API",
        "version": "1.0.0"
    }


@app.post("/agents", response_model=Agent, status_code=201)
async def create_agent(agent: AgentCreate):
    """
    Create a new agent

    Returns the created agent with generated ID and timestamps
    """
    conn = get_db()
    cursor = conn.cursor()

    # Generate unique ID
    agent_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    try:
        cursor.execute("""
            INSERT INTO agents (
                id, name, country, city,
                cost_competitiveness, on_time_delivery, reliability,
                transparency, service_quality, flexibility_communication,
                automation_enabled, created_at, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            agent_id,
            agent.name,
            agent.country,
            agent.city,
            agent.ratings.costCompetitiveness,
            agent.ratings.onTimeDelivery,
            agent.ratings.reliability,
            agent.ratings.transparency,
            agent.ratings.serviceQuality,
            agent.ratings.flexibilityCommunication,
            1 if agent.automationEnabled else 0,
            now,
            now
        ))

        conn.commit()

        # Fetch and return the created agent
        cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
        row = cursor.fetchone()

        return agent_from_row(row)

    except sqlite3.IntegrityError as e:
        raise HTTPException(status_code=400, detail=f"Database error: {str(e)}")
    finally:
        conn.close()


@app.get("/agents", response_model=List[Agent])
async def get_all_agents(
        skip: int = 0,
        limit: int = 100,
        automation_enabled: Optional[bool] = None,
        country: Optional[str] = None
):
    """
    Get all agents with optional filtering

    Query parameters:
    - skip: Number of records to skip (pagination)
    - limit: Maximum number of records to return
    - automation_enabled: Filter by automation status
    - country: Filter by country
    """
    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM agents WHERE 1=1"
    params = []

    # Apply filters
    if automation_enabled is not None:
        query += " AND automation_enabled = ?"
        params.append(1 if automation_enabled else 0)

    if country:
        query += " AND country = ?"
        params.append(country)

    # Add ordering and pagination
    query += " ORDER BY last_updated DESC LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [agent_from_row(row) for row in rows]


@app.get("/agents/{agent_id}", response_model=Agent)
async def get_agent_by_id(agent_id: str):
    """
    Get a specific agent by ID

    Returns 404 if agent not found
    """
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

    return agent_from_row(row)


@app.put("/agents/{agent_id}", response_model=Agent)
async def update_agent(agent_id: str, agent_update: AgentUpdate):
    """
    Update an existing agent

    Only provided fields will be updated.
    Returns 404 if agent not found.
    """
    conn = get_db()
    cursor = conn.cursor()

    # Check if agent exists
    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

    # Build update query dynamically based on provided fields
    updates = []
    params = []

    if agent_update.name is not None:
        updates.append("name = ?")
        params.append(agent_update.name)

    if agent_update.country is not None:
        updates.append("country = ?")
        params.append(agent_update.country)

    if agent_update.city is not None:
        updates.append("city = ?")
        params.append(agent_update.city)

    if agent_update.ratings is not None:
        updates.extend([
            "cost_competitiveness = ?",
            "on_time_delivery = ?",
            "reliability = ?",
            "transparency = ?",
            "service_quality = ?",
            "flexibility_communication = ?"
        ])
        params.extend([
            agent_update.ratings.costCompetitiveness,
            agent_update.ratings.onTimeDelivery,
            agent_update.ratings.reliability,
            agent_update.ratings.transparency,
            agent_update.ratings.serviceQuality,
            agent_update.ratings.flexibilityCommunication
        ])

    if agent_update.automationEnabled is not None:
        updates.append("automation_enabled = ?")
        params.append(1 if agent_update.automationEnabled else 0)

    # Always update last_updated
    updates.append("last_updated = ?")
    params.append(datetime.utcnow().isoformat())

    # Add agent_id to params
    params.append(agent_id)

    # Execute update
    query = f"UPDATE agents SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(query, params)
    conn.commit()

    # Fetch and return updated agent
    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    return agent_from_row(row)


@app.patch("/agents/{agent_id}/automation", response_model=Agent)
async def toggle_automation(agent_id: str, enabled: bool):
    """
    Toggle automation for a specific agent

    Quick endpoint for enabling/disabling automation without full update
    """
    conn = get_db()
    cursor = conn.cursor()

    # Check if agent exists
    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

    # Update automation status
    cursor.execute("""
        UPDATE agents 
        SET automation_enabled = ?, last_updated = ?
        WHERE id = ?
    """, (1 if enabled else 0, datetime.utcnow().isoformat(), agent_id))

    conn.commit()

    # Fetch and return updated agent
    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    return agent_from_row(row)


@app.delete("/agents/{agent_id}", status_code=204)
async def delete_agent(agent_id: str):
    """
    Delete an agent

    Returns 204 No Content on success
    Returns 404 if agent not found
    """
    conn = get_db()
    cursor = conn.cursor()

    # Check if agent exists
    cursor.execute("SELECT id FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

    # Delete agent
    cursor.execute("DELETE FROM agents WHERE id = ?", (agent_id,))
    conn.commit()
    conn.close()

    return None


@app.get("/agents/stats/summary")
async def get_stats_summary():
    """
    Get summary statistics about all agents

    Returns:
    - Total agents
    - Agents with automation enabled
    - Average rating across all criteria
    - Top performing agents
    """
    conn = get_db()
    cursor = conn.cursor()

    # Total agents
    cursor.execute("SELECT COUNT(*) FROM agents")
    total_agents = cursor.fetchone()[0]

    # Automation enabled count
    cursor.execute("SELECT COUNT(*) FROM agents WHERE automation_enabled = 1")
    auto_enabled = cursor.fetchone()[0]

    # Average ratings (handle empty table)
    if total_agents == 0:
        conn.close()
        return {
            "totalAgents": 0,
            "autoLearningAgents": 0,
            "averageRatings": {
                "costCompetitiveness": 0,
                "onTimeDelivery": 0,
                "reliability": 0,
                "transparency": 0,
                "serviceQuality": 0,
                "flexibilityCommunication": 0
            },
            "overallAverageRating": 0,
            "topAgents": []
        }

    cursor.execute("""
        SELECT 
            AVG(cost_competitiveness),
            AVG(on_time_delivery),
            AVG(reliability),
            AVG(transparency),
            AVG(service_quality),
            AVG(flexibility_communication)
        FROM agents
    """)
    avg_ratings = cursor.fetchone()

    # Top 5 agents by overall rating
    cursor.execute("""
        SELECT id, name, 
            (cost_competitiveness + on_time_delivery + reliability + 
             transparency + service_quality + flexibility_communication) / 6.0 as avg_rating
        FROM agents
        ORDER BY avg_rating DESC
        LIMIT 5
    """)
    top_agents = [
        {"id": row[0], "name": row[1], "avgRating": round(row[2], 2)}
        for row in cursor.fetchall()
    ]

    conn.close()

    return {
        "totalAgents": total_agents,
        "autoLearningAgents": auto_enabled,
        "averageRatings": {
            "costCompetitiveness": round(avg_ratings[0] or 0, 2),
            "onTimeDelivery": round(avg_ratings[1] or 0, 2),
            "reliability": round(avg_ratings[2] or 0, 2),
            "transparency": round(avg_ratings[3] or 0, 2),
            "serviceQuality": round(avg_ratings[4] or 0, 2),
            "flexibilityCommunication": round(avg_ratings[5] or 0, 2)
        },
        "overallAverageRating": round(sum(r or 0 for r in avg_ratings) / 6, 2) if avg_ratings else 0,
        "topAgents": top_agents
    }


@app.get("/agents/search/{query}")
async def search_agents(query: str):
    """
    Search agents by name, country, or city

    Returns agents matching the search query (case-insensitive)
    """
    conn = get_db()
    cursor = conn.cursor()

    search_pattern = f"%{query}%"

    cursor.execute("""
        SELECT * FROM agents 
        WHERE name LIKE ? OR country LIKE ? OR city LIKE ?
        ORDER BY name
    """, (search_pattern, search_pattern, search_pattern))

    rows = cursor.fetchall()
    conn.close()

    return [agent_from_row(row) for row in rows]


if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 60)
    print("🚀 Cargo Agent Management API")
    print("=" * 60)
    print("\n📋 Available Endpoints:")
    print("  POST   /agents              - Create new agent")
    print("  GET    /agents              - Get all agents")
    print("  GET    /agents/{id}         - Get agent by ID")
    print("  PUT    /agents/{id}         - Update agent")
    print("  PATCH  /agents/{id}/automation - Toggle automation")
    print("  DELETE /agents/{id}         - Delete agent")
    print("  GET    /agents/stats/summary - Get statistics")
    print("  GET    /agents/search/{query} - Search agents")
    print("\n📖 API Documentation: http://localhost:8000/docs")
    print("💾 Database: cargo_system.db\n")

    uvicorn.run(app, host="0.0.0.0", port=8000)