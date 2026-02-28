"""
FastAPI Implementation for Cargo Agent Rating System
Complete REST API with SQLite database
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Optional, List
from datetime import datetime
import sqlite3
import json
from cargo_rating_system import CargoAgentRatingSystem

app = FastAPI(
    title="Cargo Agent Rating API",
    description="Rate cargo service agents based on shipment performance",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize rating system
rating_system = CargoAgentRatingSystem()

# Database setup
DB_PATH = "cargo_ratings.db"


def init_database():
    """Initialize SQLite database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Agents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            agent_id TEXT PRIMARY KEY,
            agent_name TEXT NOT NULL,
            company TEXT,
            email TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_reviews INTEGER DEFAULT 0,
            overall_rating REAL DEFAULT 0.0,
            cost_rating REAL DEFAULT 0.0,
            reliability_rating REAL DEFAULT 0.0,
            on_time_rating REAL DEFAULT 0.0,
            service_rating REAL DEFAULT 0.0,
            flexibility_rating REAL DEFAULT 0.0,
            transparency_rating REAL DEFAULT 0.0,
            incident_counts TEXT DEFAULT '{}'
        )
    """)

    # Reviews table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            incoterm TEXT NOT NULL,
            route TEXT NOT NULL,
            review_date TEXT NOT NULL,
            incident_flags TEXT NOT NULL,
            cost_rating REAL,
            reliability_rating REAL,
            on_time_rating REAL,
            service_rating REAL,
            flexibility_rating REAL,
            transparency_rating REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (agent_id) REFERENCES agents(agent_id)
        )
    """)

    conn.commit()
    conn.close()


# Initialize DB on startup
init_database()


# Pydantic models
class IncidentFlags(BaseModel):
    delay: bool = False
    damage: bool = False
    billing_issues: bool = False
    communication_issues: bool = False
    documentation_issues: bool = False
    missed_cutoff: bool = False


class ReviewInput(BaseModel):
    agent_id: str = Field(..., description="Unique agent identifier")
    mode: str = Field(..., description="Shipment mode (FCL, LCL, AIR, TRUCK, RAIL)")
    incoterm: str = Field(..., description="Incoterm (FOB, CIF, DDP, etc.)")
    route: str = Field(..., description="Origin-Destination route")
    date: str = Field(..., description="Shipment date (YYYY-MM-DD)")
    incident_flags: IncidentFlags


class AgentCreate(BaseModel):
    agent_id: str
    agent_name: str
    company: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class AgentStats(BaseModel):
    agent_id: str
    agent_name: str
    total_reviews: int
    overall_rating: float
    ratings: Dict[str, float]
    incident_counts: Dict[str, int]


# API Endpoints

@app.get("/")
async def root():
    """API health check"""
    return {
        "status": "running",
        "message": "Cargo Agent Rating API",
        "version": "1.0.0"
    }


@app.post("/agents/", response_model=dict)
async def create_agent(agent: AgentCreate):
    """Create a new cargo agent"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO agents (agent_id, agent_name, company, email, phone)
            VALUES (?, ?, ?, ?, ?)
        """, (agent.agent_id, agent.agent_name, agent.company, agent.email, agent.phone))
        conn.commit()
        return {"message": "Agent created successfully", "agent_id": agent.agent_id}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Agent ID already exists")
    finally:
        conn.close()


@app.get("/agents/{agent_id}", response_model=AgentStats)
async def get_agent_stats(agent_id: str):
    """Get agent statistics and ratings"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT agent_id, agent_name, total_reviews, overall_rating,
               cost_rating, reliability_rating, on_time_rating,
               service_rating, flexibility_rating, transparency_rating,
               incident_counts
        FROM agents WHERE agent_id = ?
    """, (agent_id,))

    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Agent not found")

    return {
        "agent_id": row[0],
        "agent_name": row[1],
        "total_reviews": row[2],
        "overall_rating": row[3],
        "ratings": {
            "cost": row[4],
            "reliability": row[5],
            "on_time": row[6],
            "service": row[7],
            "flexibility": row[8],
            "transparency": row[9]
        },
        "incident_counts": json.loads(row[10])
    }


@app.get("/agents/", response_model=List[dict])
async def list_agents(skip: int = 0, limit: int = 100):
    """List all agents"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT agent_id, agent_name, company, total_reviews, overall_rating
        FROM agents
        ORDER BY overall_rating DESC
        LIMIT ? OFFSET ?
    """, (limit, skip))

    agents = []
    for row in cursor.fetchall():
        agents.append({
            "agent_id": row[0],
            "agent_name": row[1],
            "company": row[2],
            "total_reviews": row[3],
            "overall_rating": row[4]
        })

    conn.close()
    return agents


@app.post("/reviews/", response_model=dict)
async def submit_review(review: ReviewInput):
    """Submit a new review and update agent ratings"""

    # Check if agent exists
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE agent_id = ?", (review.agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found. Create agent first.")

    # Calculate ratings
    review_data = {
        'mode': review.mode,
        'incoterm': review.incoterm,
        'route': review.route,
        'date': review.date,
        'incident_flags': review.incident_flags.dict()
    }

    ratings = rating_system.calculate_ratings(review_data)

    # Get current agent stats
    cursor.execute("""
        SELECT total_reviews, cost_rating, reliability_rating, on_time_rating,
               service_rating, flexibility_rating, transparency_rating, incident_counts
        FROM agents WHERE agent_id = ?
    """, (review.agent_id,))

    current = cursor.fetchone()
    n = current[0] + 1  # New total reviews

    # Calculate new running averages
    new_ratings = {}
    criteria = ['cost', 'reliability', 'on_time', 'service', 'flexibility', 'transparency']
    for i, criterion in enumerate(criteria):
        old_avg = current[i + 1]
        new_rating = ratings[criterion]
        new_ratings[criterion] = round(old_avg + (new_rating - old_avg) / n, 2)

    # Update incident counts
    incident_counts = json.loads(current[7])
    for incident_type, occurred in review.incident_flags.dict().items():
        if occurred:
            incident_counts[incident_type] = incident_counts.get(incident_type, 0) + 1

    # Calculate overall rating
    weights = {
        'reliability': 0.25,
        'on_time': 0.25,
        'service': 0.20,
        'cost': 0.15,
        'transparency': 0.10,
        'flexibility': 0.05
    }
    overall = sum(new_ratings[c] * weights[c] for c in criteria)

    # Insert review
    cursor.execute("""
        INSERT INTO reviews (
            agent_id, mode, incoterm, route, review_date, incident_flags,
            cost_rating, reliability_rating, on_time_rating,
            service_rating, flexibility_rating, transparency_rating
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        review.agent_id, review.mode, review.incoterm, review.route, review.date,
        json.dumps(review.incident_flags.dict()),
        ratings['cost'], ratings['reliability'], ratings['on_time'],
        ratings['service'], ratings['flexibility'], ratings['transparency']
    ))

    # Update agent stats
    cursor.execute("""
        UPDATE agents SET
            total_reviews = ?,
            overall_rating = ?,
            cost_rating = ?,
            reliability_rating = ?,
            on_time_rating = ?,
            service_rating = ?,
            flexibility_rating = ?,
            transparency_rating = ?,
            incident_counts = ?
        WHERE agent_id = ?
    """, (
        n, round(overall, 2),
        new_ratings['cost'], new_ratings['reliability'], new_ratings['on_time'],
        new_ratings['service'], new_ratings['flexibility'], new_ratings['transparency'],
        json.dumps(incident_counts),
        review.agent_id
    ))

    conn.commit()
    review_id = cursor.lastrowid
    conn.close()

    return {
        "message": "Review submitted successfully",
        "review_id": review_id,
        "ratings": ratings,
        "updated_overall_rating": round(overall, 2)
    }


@app.get("/reviews/{agent_id}", response_model=List[dict])
async def get_agent_reviews(agent_id: str, skip: int = 0, limit: int = 50):
    """Get all reviews for an agent"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT review_id, mode, incoterm, route, review_date, incident_flags,
               cost_rating, reliability_rating, on_time_rating,
               service_rating, flexibility_rating, transparency_rating,
               created_at
        FROM reviews
        WHERE agent_id = ?
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    """, (agent_id, limit, skip))

    reviews = []
    for row in cursor.fetchall():
        reviews.append({
            "review_id": row[0],
            "mode": row[1],
            "incoterm": row[2],
            "route": row[3],
            "review_date": row[4],
            "incident_flags": json.loads(row[5]),
            "ratings": {
                "cost": row[6],
                "reliability": row[7],
                "on_time": row[8],
                "service": row[9],
                "flexibility": row[10],
                "transparency": row[11]
            },
            "created_at": row[12]
        })

    conn.close()
    return reviews


@app.post("/reviews/calculate", response_model=dict)
async def calculate_ratings_preview(review: ReviewInput):
    """Calculate ratings without saving (preview mode)"""
    review_data = {
        'mode': review.mode,
        'incoterm': review.incoterm,
        'route': review.route,
        'date': review.date,
        'incident_flags': review.incident_flags.dict()
    }

    ratings = rating_system.calculate_ratings(review_data)
    explanation = rating_system.get_rating_explanation(review_data)

    return {
        "ratings": ratings,
        "explanation": explanation
    }


if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 60)
    print("🚀 Starting Cargo Agent Rating API")
    print("=" * 60)
    print("\n📖 API Documentation: http://localhost:8000/docs")
    print("💾 Database: cargo_ratings.db")
    print("\n")

    uvicorn.run(app, host="0.0.0.0", port=8000)