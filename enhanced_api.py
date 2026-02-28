"""
Enhanced FastAPI with Comment Sentiment Analysis
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Optional, List
from datetime import datetime
import sqlite3
import json
from enhanced_rating_system import EnhancedCargoRatingSystem

app = FastAPI(
    title="Cargo Agent Rating API (Enhanced)",
    description="Rate cargo agents with incident tracking + sentiment analysis",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize enhanced rating system
rating_system = EnhancedCargoRatingSystem()

DB_PATH = "cargo_ratings_enhanced.db"


def init_database():
    """Initialize database with comment support"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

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
            incident_counts TEXT DEFAULT '{}',
            avg_sentiment REAL DEFAULT 0.0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            incoterm TEXT NOT NULL,
            route TEXT NOT NULL,
            review_date TEXT NOT NULL,
            incident_flags TEXT NOT NULL,
            comment TEXT,
            comment_sentiment REAL,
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
    agent_id: str = Field(..., description="Agent identifier")
    mode: str = Field(..., description="FCL, LCL, AIR, TRUCK, RAIL")
    incoterm: str = Field(..., description="FOB, CIF, DDP, etc.")
    route: str = Field(..., description="Origin-Destination")
    date: str = Field(..., description="YYYY-MM-DD")
    incident_flags: IncidentFlags
    comment: Optional[str] = Field(None, description="User's review comment")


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
    avg_sentiment: float
    ratings: Dict[str, float]
    incident_counts: Dict[str, int]
    recent_comments: Optional[List[Dict]] = None


@app.get("/")
async def root():
    return {
        "status": "running",
        "message": "Enhanced Cargo Agent Rating API",
        "version": "2.0.0",
        "features": ["incident_tracking", "sentiment_analysis"]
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
        return {"message": "Agent created", "agent_id": agent.agent_id}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Agent ID already exists")
    finally:
        conn.close()


@app.get("/agents/{agent_id}", response_model=AgentStats)
async def get_agent_stats(agent_id: str, include_comments: bool = False):
    """Get agent statistics"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT agent_id, agent_name, total_reviews, overall_rating,
               cost_rating, reliability_rating, on_time_rating,
               service_rating, flexibility_rating, transparency_rating,
               incident_counts, avg_sentiment
        FROM agents WHERE agent_id = ?
    """, (agent_id,))

    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    result = {
        "agent_id": row[0],
        "agent_name": row[1],
        "total_reviews": row[2],
        "overall_rating": row[3],
        "avg_sentiment": row[11],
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

    # Include recent comments if requested
    if include_comments:
        cursor.execute("""
            SELECT comment, comment_sentiment, review_date, created_at
            FROM reviews
            WHERE agent_id = ? AND comment IS NOT NULL
            ORDER BY created_at DESC
            LIMIT 10
        """, (agent_id,))

        comments = []
        for c_row in cursor.fetchall():
            comments.append({
                "comment": c_row[0],
                "sentiment": c_row[1],
                "date": c_row[2],
                "created_at": c_row[3]
            })
        result["recent_comments"] = comments

    conn.close()
    return result


@app.get("/agents/", response_model=List[dict])
async def list_agents(skip: int = 0, limit: int = 100):
    """List all agents"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT agent_id, agent_name, company, total_reviews, overall_rating, avg_sentiment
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
            "overall_rating": row[4],
            "avg_sentiment": row[5]
        })

    conn.close()
    return agents


@app.post("/reviews/", response_model=dict)
async def submit_review(review: ReviewInput):
    """Submit review with optional comment"""

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check agent exists
    cursor.execute("SELECT * FROM agents WHERE agent_id = ?", (review.agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    # Prepare review data
    review_data = {
        'mode': review.mode,
        'incoterm': review.incoterm,
        'route': review.route,
        'date': review.date,
        'incident_flags': review.incident_flags.dict(),
        'comment': review.comment or ''
    }

    # Calculate ratings with sentiment analysis
    ratings = rating_system.calculate_ratings(review_data)

    # Analyze comment sentiment
    comment_sentiment = 0.0
    if review.comment:
        sentiment_analysis = rating_system.analyze_comment_sentiment(review.comment)
        comment_sentiment = sentiment_analysis['overall_sentiment']

    # Get current agent stats
    cursor.execute("""
        SELECT total_reviews, cost_rating, reliability_rating, on_time_rating,
               service_rating, flexibility_rating, transparency_rating, 
               incident_counts, avg_sentiment
        FROM agents WHERE agent_id = ?
    """, (review.agent_id,))

    current = cursor.fetchone()
    n = current[0] + 1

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

    # Update average sentiment
    old_sentiment = current[8]
    new_avg_sentiment = round(old_sentiment + (comment_sentiment - old_sentiment) / n, 3)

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
            comment, comment_sentiment,
            cost_rating, reliability_rating, on_time_rating,
            service_rating, flexibility_rating, transparency_rating
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        review.agent_id, review.mode, review.incoterm, review.route, review.date,
        json.dumps(review.incident_flags.dict()),
        review.comment, comment_sentiment,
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
            incident_counts = ?,
            avg_sentiment = ?
        WHERE agent_id = ?
    """, (
        n, round(overall, 2),
        new_ratings['cost'], new_ratings['reliability'], new_ratings['on_time'],
        new_ratings['service'], new_ratings['flexibility'], new_ratings['transparency'],
        json.dumps(incident_counts),
        new_avg_sentiment,
        review.agent_id
    ))

    conn.commit()
    review_id = cursor.lastrowid
    conn.close()

    return {
        "message": "Review submitted successfully",
        "review_id": review_id,
        "ratings": ratings,
        "updated_overall_rating": round(overall, 2),
        "comment_sentiment": comment_sentiment if review.comment else None
    }


@app.get("/reviews/{agent_id}", response_model=List[dict])
async def get_agent_reviews(agent_id: str, skip: int = 0, limit: int = 50):
    """Get reviews for an agent"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT review_id, mode, incoterm, route, review_date, incident_flags,
               comment, comment_sentiment,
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
            "comment": row[6],
            "comment_sentiment": row[7],
            "ratings": {
                "cost": row[8],
                "reliability": row[9],
                "on_time": row[10],
                "service": row[11],
                "flexibility": row[12],
                "transparency": row[13]
            },
            "created_at": row[14]
        })

    conn.close()
    return reviews


@app.post("/reviews/calculate", response_model=dict)
async def calculate_ratings_preview(review: ReviewInput):
    """Preview ratings without saving"""
    review_data = {
        'mode': review.mode,
        'incoterm': review.incoterm,
        'route': review.route,
        'date': review.date,
        'incident_flags': review.incident_flags.dict(),
        'comment': review.comment or ''
    }

    ratings = rating_system.calculate_ratings(review_data)
    explanation = rating_system.get_rating_explanation(review_data)

    return {
        "ratings": ratings,
        "explanation": explanation
    }


@app.get("/sentiment/analyze")
async def analyze_text(text: str):
    """Analyze sentiment of arbitrary text"""
    analysis = rating_system.analyze_comment_sentiment(text)
    return {
        "text": text,
        "overall_sentiment": analysis['overall_sentiment'],
        "sentiment_label": rating_system._get_sentiment_label(analysis['overall_sentiment']),
        "criteria_sentiment": analysis['criteria_sentiment']
    }


if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 60)
    print("🚀 Enhanced Cargo Agent Rating API")
    print("=" * 60)
    print("\n✨ Features:")
    print("  • Incident-based rating")
    print("  • Sentiment analysis from comments")
    print("  • Criteria-specific sentiment detection")
    print("\n📖 Docs: http://localhost:8000/docs")
    print("💾 Database: cargo_ratings_enhanced.db\n")

    uvicorn.run(app, host="0.0.0.0", port=8000)