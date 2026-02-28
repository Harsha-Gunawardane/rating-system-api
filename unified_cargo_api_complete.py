"""
Complete Unified Cargo System API
- Agent Management
- Inquiry/TOPSIS Ranking
- Feedback Management with Auto-Rating Updates
- Rating History Tracking (Last 10 Changes)
"""

import json
import sqlite3
import uuid
from datetime import datetime
from typing import Optional, List, Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Import the enhanced rating system
from enhanced_rating_system import EnhancedCargoRatingSystem

app = FastAPI(
    title="Unified Cargo System API",
    description="Complete system: Agents, Inquiries, Feedbacks with Auto-Rating",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "cargo_system.db"

# Initialize rating system
rating_system = EnhancedCargoRatingSystem()


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

# Agent Models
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


# Inquiry Models
class CriteriaWeights(BaseModel):
    costCompetitiveness: float
    onTimeDelivery: float
    reliability: float
    transparency: float
    serviceQuality: float
    flexibilityCommunication: float


class ShipmentDetails(BaseModel):
    origin: str
    destination: str
    direction: Literal['Import', 'Export', 'Transshipment']
    mode: Literal['LCL', 'FCL', 'Air', 'Courier']
    cargoType: Literal['General', 'DG', 'Fragile', 'High Value']
    volume: float
    grossWeight: float
    incoterm: str
    urgency: Literal['deadline', 'flexible']
    deadlineDate: Optional[str] = None
    notes: str = ""


class RankedAgent(BaseModel):
    id: str
    name: str
    country: str
    city: str
    ratings: AgentRatings
    automationEnabled: bool
    createdAt: str
    lastUpdated: str
    topsisScore: float
    rank: int
    isShortlisted: bool
    topContributingCriteria: List[str]
    strengths: List[str]
    riskNotes: List[str]


class InquiryCreate(BaseModel):
    shipmentDetails: ShipmentDetails
    criteriaWeights: CriteriaWeights
    shortlistSize: Literal[3, 4, 5] = 3


class InquiryUpdate(BaseModel):
    shipmentDetails: Optional[ShipmentDetails] = None
    criteriaWeights: Optional[CriteriaWeights] = None
    shortlistSize: Optional[Literal[3, 4, 5]] = None
    status: Optional[Literal['draft', 'completed', 'archived']] = None


class Inquiry(BaseModel):
    id: str
    createdAt: str
    shipmentDetails: ShipmentDetails
    criteriaWeights: CriteriaWeights
    rankedAgents: List[RankedAgent]
    shortlistSize: Literal[3, 4, 5]
    status: Literal['draft', 'completed', 'archived']


# Feedback Models
class IncidentFlags(BaseModel):
    delay: bool = False
    damage: bool = False
    billingIssues: bool = False
    communicationIssues: bool = False
    documentationIssues: bool = False
    missedCutoff: bool = False


class FeedbackCreate(BaseModel):
    agentId: str
    mode: Literal['LCL', 'FCL', 'Air', 'Courier']
    incoterm: str
    route: str
    date: Optional[str] = None
    incidentFlags: IncidentFlags
    detailedComment: str = Field(..., min_length=10)


class FeedbackUpdate(BaseModel):
    mode: Optional[Literal['LCL', 'FCL', 'Air', 'Courier']] = None
    incoterm: Optional[str] = None
    route: Optional[str] = None
    date: Optional[str] = None
    incidentFlags: Optional[IncidentFlags] = None
    detailedComment: Optional[str] = None


class Feedback(BaseModel):
    id: str
    agentId: str
    agentName: str
    mode: str
    incoterm: str
    route: str
    date: Optional[str]
    incidentFlags: IncidentFlags
    detailedComment: str
    calculatedRatings: Optional[dict] = None
    sentimentScore: Optional[float] = None
    createdAt: str
    updatedAt: str


# Rating History Model
class RatingHistory(BaseModel):
    id: str
    agentId: str
    agentName: str
    feedbackId: str
    previousRatings: AgentRatings
    newRatings: AgentRatings
    changeReason: str  # "feedback_added", "manual_update"
    changedAt: str


# ============================================================================
# DATABASE SETUP
# ============================================================================

def init_database():
    """Initialize all tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Agents table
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
            total_feedbacks INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            last_updated TEXT NOT NULL
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_agent_name ON agents(name)")

    # Inquiries table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inquiries (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            shipment_details TEXT NOT NULL,
            criteria_weights TEXT NOT NULL,
            ranked_agents TEXT NOT NULL,
            shortlist_size INTEGER NOT NULL,
            status TEXT NOT NULL,
            last_updated TEXT NOT NULL
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_inquiry_status ON inquiries(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_inquiry_created ON inquiries(created_at)")

    # Feedbacks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS feedbacks (
            id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            mode TEXT NOT NULL,
            incoterm TEXT NOT NULL,
            route TEXT NOT NULL,
            date TEXT,
            delay INTEGER NOT NULL DEFAULT 0,
            damage INTEGER NOT NULL DEFAULT 0,
            billing_issues INTEGER NOT NULL DEFAULT 0,
            communication_issues INTEGER NOT NULL DEFAULT 0,
            documentation_issues INTEGER NOT NULL DEFAULT 0,
            missed_cutoff INTEGER NOT NULL DEFAULT 0,
            detailed_comment TEXT NOT NULL,
            calculated_ratings TEXT,
            sentiment_score REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_agent ON feedbacks(agent_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_date ON feedbacks(created_at)")

    # Rating History table (NEW!)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rating_history (
            id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            feedback_id TEXT,
            previous_cost REAL NOT NULL,
            previous_ontime REAL NOT NULL,
            previous_reliability REAL NOT NULL,
            previous_transparency REAL NOT NULL,
            previous_service REAL NOT NULL,
            previous_flexibility REAL NOT NULL,
            new_cost REAL NOT NULL,
            new_ontime REAL NOT NULL,
            new_reliability REAL NOT NULL,
            new_transparency REAL NOT NULL,
            new_service REAL NOT NULL,
            new_flexibility REAL NOT NULL,
            change_reason TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_rating_history_agent ON rating_history(agent_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_rating_history_date ON rating_history(changed_at)")

    conn.commit()
    conn.close()


init_database()


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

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
        createdAt=row[12],
        lastUpdated=row[13]
    )


def save_rating_history(cursor, agent_id: str, agent_name: str,
                        previous_ratings: dict, new_ratings: dict,
                        feedback_id: str = None, reason: str = "feedback_added"):
    """Save rating change to history"""
    history_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    cursor.execute("""
        INSERT INTO rating_history (
            id, agent_id, agent_name, feedback_id,
            previous_cost, previous_ontime, previous_reliability,
            previous_transparency, previous_service, previous_flexibility,
            new_cost, new_ontime, new_reliability,
            new_transparency, new_service, new_flexibility,
            change_reason, changed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        history_id, agent_id, agent_name, feedback_id,
        previous_ratings['cost'], previous_ratings['on_time'], previous_ratings['reliability'],
        previous_ratings['transparency'], previous_ratings['service'], previous_ratings['flexibility'],
        new_ratings['cost'], new_ratings['on_time'], new_ratings['reliability'],
        new_ratings['transparency'], new_ratings['service'], new_ratings['flexibility'],
        reason, now
    ))


def update_agent_ratings_from_feedback(cursor, agent_id: str, feedback_data: dict):
    """
    Calculate new ratings using EnhancedCargoRatingSystem and update agent
    Returns: (calculated_ratings, sentiment_score, rating_changes)
    """
    # Get current agent stats
    cursor.execute("""
        SELECT name, cost_competitiveness, on_time_delivery, reliability,
               transparency, service_quality, flexibility_communication, total_feedbacks
        FROM agents WHERE id = ?
    """, (agent_id,))

    agent_row = cursor.fetchone()
    if not agent_row:
        return None, None, None

    agent_name = agent_row[0]
    current_ratings = {
        'cost': agent_row[1],
        'on_time': agent_row[2],
        'reliability': agent_row[3],
        'transparency': agent_row[4],
        'service': agent_row[5],
        'flexibility': agent_row[6]
    }
    n = agent_row[7]  # total feedbacks before this one

    # Prepare review data for rating system
    review_data = {
        'mode': feedback_data['mode'],
        'incoterm': feedback_data['incoterm'],
        'route': feedback_data['route'],
        'date': feedback_data.get('date', ''),
        'incident_flags': feedback_data['incident_flags'],
        'comment': feedback_data['detailed_comment']
    }

    # Calculate ratings for THIS feedback
    calculated_ratings = rating_system.calculate_ratings(review_data)

    # Get sentiment score
    sentiment_analysis = rating_system.analyze_comment_sentiment(
        feedback_data['detailed_comment']
    )
    sentiment_score = sentiment_analysis['overall_sentiment']

    # Calculate running average (incremental update)
    n_new = n + 1
    new_ratings = {}

    for criterion in ['cost', 'on_time', 'reliability', 'transparency', 'service', 'flexibility']:
        old_avg = current_ratings[criterion]
        new_rating = calculated_ratings[criterion]
        # Running average formula: new_avg = old_avg + (new_value - old_avg) / n
        new_ratings[criterion] = round(old_avg + (new_rating - old_avg) / n_new, 2)

    # Save to rating history
    save_rating_history(
        cursor, agent_id, agent_name,
        current_ratings, new_ratings,
        feedback_id=None,  # Will be set after feedback is inserted
        reason="feedback_added"
    )

    # Update agent
    cursor.execute("""
        UPDATE agents SET
            cost_competitiveness = ?,
            on_time_delivery = ?,
            reliability = ?,
            transparency = ?,
            service_quality = ?,
            flexibility_communication = ?,
            total_feedbacks = ?,
            last_updated = ?
        WHERE id = ?
    """, (
        new_ratings['cost'],
        new_ratings['on_time'],
        new_ratings['reliability'],
        new_ratings['transparency'],
        new_ratings['service'],
        new_ratings['flexibility'],
        n_new,
        datetime.utcnow().isoformat(),
        agent_id
    ))

    rating_changes = {
        'previous': current_ratings,
        'new': new_ratings,
        'calculated_for_feedback': calculated_ratings
    }

    return calculated_ratings, sentiment_score, rating_changes


def calculate_topsis(agents: List[dict], weights: dict) -> List[dict]:
    """Calculate TOPSIS scores (same as before)"""
    if not agents:
        return []

    if len(agents) == 1:
        agent = agents[0].copy()
        agent['topsisScore'] = 1.0
        agent['rank'] = 1
        agent['isShortlisted'] = True
        agent['topContributingCriteria'] = ['All Criteria']

        criteria_labels = {
            'cost_competitiveness': 'Cost Competitiveness',
            'on_time_delivery': 'On-Time Delivery',
            'reliability': 'Reliability',
            'transparency': 'Transparency',
            'service_quality': 'Service Quality',
            'flexibility_communication': 'Flexibility & Communication'
        }

        strengths = []
        for c, label in criteria_labels.items():
            if agent[c] >= 4.0:
                strengths.append(f"{label}: {agent[c]:.1f}/5.0")
        agent['strengths'] = strengths

        risks = []
        for c, label in criteria_labels.items():
            if agent[c] < 3.0:
                risks.append(f"Lower {label} ({agent[c]:.1f}/5.0)")
        agent['riskNotes'] = risks

        return [agent]

    criteria = ['cost_competitiveness', 'on_time_delivery', 'reliability',
                'transparency', 'service_quality', 'flexibility_communication']

    matrix = np.array([[agent[c] for c in criteria] for agent in agents], dtype=float)

    weight_array = np.array([
        weights['costCompetitiveness'],
        weights['onTimeDelivery'],
        weights['reliability'],
        weights['transparency'],
        weights['serviceQuality'],
        weights['flexibilityCommunication']
    ], dtype=float)

    weight_sum = np.sum(weight_array)
    if weight_sum > 0:
        weight_array = weight_array / weight_sum
    else:
        weight_array = np.ones(6, dtype=float) / 6.0

    epsilon = 1e-10
    col_sums = np.sqrt(np.sum(matrix ** 2, axis=0))
    col_sums = np.where(col_sums < epsilon, epsilon, col_sums)
    normalized = matrix / col_sums

    weighted = normalized * weight_array

    ideal_best = np.max(weighted, axis=0)
    ideal_worst = np.min(weighted, axis=0)

    dist_best = np.sqrt(np.sum((weighted - ideal_best) ** 2, axis=1))
    dist_worst = np.sqrt(np.sum((weighted - ideal_worst) ** 2, axis=1))

    denominator = dist_best + dist_worst
    denominator = np.where(denominator < epsilon, epsilon, denominator)
    scores = dist_worst / denominator

    scores = np.nan_to_num(scores, nan=0.5, posinf=0.5, neginf=0.5)
    scores = np.clip(scores, 0.0, 1.0)

    ranked_agents = []
    for idx, agent in enumerate(agents):
        agent_copy = agent.copy()
        agent_copy['topsisScore'] = float(scores[idx])
        ranked_agents.append(agent_copy)

    ranked_agents.sort(key=lambda x: x['topsisScore'], reverse=True)

    criteria_labels = {
        'cost_competitiveness': 'Cost Competitiveness',
        'on_time_delivery': 'On-Time Delivery',
        'reliability': 'Reliability',
        'transparency': 'Transparency',
        'service_quality': 'Service Quality',
        'flexibility_communication': 'Flexibility & Communication'
    }

    for rank, agent in enumerate(ranked_agents, 1):
        agent['rank'] = rank

        orig_idx = next(i for i, a in enumerate(agents) if a['id'] == agent['id'])
        agent_scores = weighted[orig_idx]

        top_indices = np.argsort(agent_scores)[-3:][::-1]
        agent['topContributingCriteria'] = [
            criteria_labels[criteria[i]] for i in top_indices
        ]

        strengths = []
        for c, label in criteria_labels.items():
            if agent[c] >= 4.0:
                strengths.append(f"{label}: {agent[c]:.1f}/5.0")
        agent['strengths'] = strengths

        risks = []
        for c, label in criteria_labels.items():
            if agent[c] < 3.0:
                risks.append(f"Lower {label} ({agent[c]:.1f}/5.0)")
        agent['riskNotes'] = risks

    return ranked_agents


def convert_agent_to_ranked(agent_dict: dict, topsis_data: dict) -> RankedAgent:
    """Convert agent dict to RankedAgent model"""
    return RankedAgent(
        id=agent_dict['id'],
        name=agent_dict['name'],
        country=agent_dict['country'],
        city=agent_dict['city'],
        ratings=AgentRatings(
            costCompetitiveness=agent_dict['cost_competitiveness'],
            onTimeDelivery=agent_dict['on_time_delivery'],
            reliability=agent_dict['reliability'],
            transparency=agent_dict['transparency'],
            serviceQuality=agent_dict['service_quality'],
            flexibilityCommunication=agent_dict['flexibility_communication']
        ),
        automationEnabled=bool(agent_dict['automation_enabled']),
        createdAt=agent_dict['created_at'],
        lastUpdated=agent_dict['last_updated'],
        topsisScore=topsis_data['topsisScore'],
        rank=topsis_data['rank'],
        isShortlisted=topsis_data['isShortlisted'],
        topContributingCriteria=topsis_data['topContributingCriteria'],
        strengths=topsis_data['strengths'],
        riskNotes=topsis_data['riskNotes']
    )


# ============================================================================
# API ENDPOINTS - ROOT
# ============================================================================

@app.get("/")
async def root():
    """API health check"""
    return {
        "status": "running",
        "message": "Unified Cargo System API with Auto-Rating",
        "version": "3.0.0",
        "features": [
            "agent_management",
            "inquiry_topsis_ranking",
            "feedback_with_auto_rating",
            "rating_history_tracking",
            "sentiment_analysis"
        ],
        "endpoints": {
            "agents": "/agents",
            "inquiries": "/inquiries",
            "feedbacks": "/feedbacks",
            "rating_history": "/agents/{id}/rating-history",
            "docs": "/docs"
        }
    }


# ============================================================================
# AGENT ENDPOINTS
# ============================================================================

@app.post("/agents", response_model=Agent, status_code=201)
async def create_agent(agent: AgentCreate):
    """Create a new agent"""
    conn = get_db()
    cursor = conn.cursor()

    agent_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    try:
        cursor.execute("""
            INSERT INTO agents (
                id, name, country, city,
                cost_competitiveness, on_time_delivery, reliability,
                transparency, service_quality, flexibility_communication,
                automation_enabled, total_feedbacks, created_at, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            agent_id, agent.name, agent.country, agent.city,
            agent.ratings.costCompetitiveness, agent.ratings.onTimeDelivery,
            agent.ratings.reliability, agent.ratings.transparency,
            agent.ratings.serviceQuality, agent.ratings.flexibilityCommunication,
            1 if agent.automationEnabled else 0, 0, now, now
        ))

        conn.commit()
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
    """Get all agents"""
    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM agents WHERE 1=1"
    params = []

    if automation_enabled is not None:
        query += " AND automation_enabled = ?"
        params.append(1 if automation_enabled else 0)

    if country:
        query += " AND country = ?"
        params.append(country)

    query += " ORDER BY last_updated DESC LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [agent_from_row(row) for row in rows]


@app.get("/agents/{agent_id}", response_model=Agent)
async def get_agent_by_id(agent_id: str):
    """Get agent by ID"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Agent not found")

    return agent_from_row(row)


@app.get("/agents/{agent_id}/rating-history", response_model=List[RatingHistory])
async def get_agent_rating_history(agent_id: str, limit: int = 10):
    """
    Get rating history for an agent (last 10 changes by default)
    Shows how ratings evolved over time
    """
    conn = get_db()
    cursor = conn.cursor()

    # Verify agent exists
    cursor.execute("SELECT name FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    cursor.execute("""
        SELECT * FROM rating_history
        WHERE agent_id = ?
        ORDER BY changed_at DESC
        LIMIT ?
    """, (agent_id, limit))

    rows = cursor.fetchall()
    conn.close()

    history = []
    for row in rows:
        history.append(RatingHistory(
            id=row[0],
            agentId=row[1],
            agentName=row[2],
            feedbackId=row[3] or "",
            previousRatings=AgentRatings(
                costCompetitiveness=row[4],
                onTimeDelivery=row[5],
                reliability=row[6],
                transparency=row[7],
                serviceQuality=row[8],
                flexibilityCommunication=row[9]
            ),
            newRatings=AgentRatings(
                costCompetitiveness=row[10],
                onTimeDelivery=row[11],
                reliability=row[12],
                transparency=row[13],
                serviceQuality=row[14],
                flexibilityCommunication=row[15]
            ),
            changeReason=row[16],
            changedAt=row[17]
        ))

    return history


@app.put("/agents/{agent_id}", response_model=Agent)
async def update_agent(agent_id: str, agent_update: AgentUpdate):
    """Update agent (saves rating history if ratings changed)"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    current = cursor.fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    updates = []
    params = []

    # Track if ratings changed
    ratings_changed = False
    previous_ratings = None
    new_ratings_dict = None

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
        ratings_changed = True
        previous_ratings = {
            'cost': current[4],
            'on_time': current[5],
            'reliability': current[6],
            'transparency': current[7],
            'service': current[8],
            'flexibility': current[9]
        }
        new_ratings_dict = {
            'cost': agent_update.ratings.costCompetitiveness,
            'on_time': agent_update.ratings.onTimeDelivery,
            'reliability': agent_update.ratings.reliability,
            'transparency': agent_update.ratings.transparency,
            'service': agent_update.ratings.serviceQuality,
            'flexibility': agent_update.ratings.flexibilityCommunication
        }

        updates.extend([
            "cost_competitiveness = ?", "on_time_delivery = ?",
            "reliability = ?", "transparency = ?",
            "service_quality = ?", "flexibility_communication = ?"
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

    updates.append("last_updated = ?")
    params.append(datetime.utcnow().isoformat())
    params.append(agent_id)

    query = f"UPDATE agents SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(query, params)

    # Save rating history if ratings changed
    if ratings_changed:
        save_rating_history(
            cursor, agent_id, current[1],  # agent_id, agent_name
            previous_ratings, new_ratings_dict,
            feedback_id=None,
            reason="manual_update"
        )

    conn.commit()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    return agent_from_row(row)


@app.patch("/agents/{agent_id}/automation", response_model=Agent)
async def toggle_automation(agent_id: str, enabled: bool):
    """Toggle automation"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    cursor.execute("""
        UPDATE agents 
        SET automation_enabled = ?, last_updated = ?
        WHERE id = ?
    """, (1 if enabled else 0, datetime.utcnow().isoformat(), agent_id))

    conn.commit()
    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    return agent_from_row(row)


@app.delete("/agents/{agent_id}", status_code=204)
async def delete_agent(agent_id: str):
    """Delete agent"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    cursor.execute("DELETE FROM agents WHERE id = ?", (agent_id,))
    conn.commit()
    conn.close()


@app.get("/agents/stats/summary")
async def get_agent_stats():
    """Get agent statistics"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM agents")
    total_agents = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM agents WHERE automation_enabled = 1")
    auto_enabled = cursor.fetchone()[0]

    if total_agents == 0:
        conn.close()
        return {
            "totalAgents": 0,
            "autoLearningAgents": 0,
            "totalFeedbacks": 0,
            "averageRatings": {
                "costCompetitiveness": 0, "onTimeDelivery": 0,
                "reliability": 0, "transparency": 0,
                "serviceQuality": 0, "flexibilityCommunication": 0
            },
            "overallAverageRating": 0,
            "topAgents": []
        }

    cursor.execute("SELECT SUM(total_feedbacks) FROM agents")
    total_feedbacks = cursor.fetchone()[0] or 0

    cursor.execute("""
        SELECT 
            AVG(cost_competitiveness), AVG(on_time_delivery),
            AVG(reliability), AVG(transparency),
            AVG(service_quality), AVG(flexibility_communication)
        FROM agents
    """)
    avg_ratings = cursor.fetchone()

    cursor.execute("""
        SELECT id, name, 
            (cost_competitiveness + on_time_delivery + reliability + 
             transparency + service_quality + flexibility_communication) / 6.0 as avg_rating,
            total_feedbacks
        FROM agents
        ORDER BY avg_rating DESC
        LIMIT 5
    """)
    top_agents = [
        {
            "id": row[0],
            "name": row[1],
            "avgRating": round(row[2], 2),
            "totalFeedbacks": row[3]
        }
        for row in cursor.fetchall()
    ]

    conn.close()

    return {
        "totalAgents": total_agents,
        "autoLearningAgents": auto_enabled,
        "totalFeedbacks": total_feedbacks,
        "averageRatings": {
            "costCompetitiveness": round(avg_ratings[0] or 0, 2),
            "onTimeDelivery": round(avg_ratings[1] or 0, 2),
            "reliability": round(avg_ratings[2] or 0, 2),
            "transparency": round(avg_ratings[3] or 0, 2),
            "serviceQuality": round(avg_ratings[4] or 0, 2),
            "flexibilityCommunication": round(avg_ratings[5] or 0, 2)
        },
        "overallAverageRating": round(sum(r or 0 for r in avg_ratings) / 6, 2),
        "topAgents": top_agents
    }


@app.get("/agents/search/{query}")
async def search_agents(query: str):
    """Search agents"""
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


# ============================================================================
# INQUIRY ENDPOINTS (Unchanged - TOPSIS ranking)
# ============================================================================


@app.get("/inquiries", response_model=List[Inquiry])
async def get_all_inquiries(
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None
):
    """Get all inquiries with optional filtering"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    query = "SELECT * FROM inquiries WHERE 1=1"
    params = []

    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    inquiries = []
    for row in rows:
        inquiries.append(Inquiry(
            id=row[0],
            createdAt=row[1],
            shipmentDetails=ShipmentDetails(**json.loads(row[2])),
            criteriaWeights=CriteriaWeights(**json.loads(row[3])),
            rankedAgents=[RankedAgent(**agent) for agent in json.loads(row[4])],
            shortlistSize=row[5],
            status=row[6]
        ))

    return inquiries


@app.post("/inquiries", response_model=Inquiry, status_code=201)
async def create_inquiry(inquiry: InquiryCreate):
    """Create inquiry with TOPSIS ranking"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents")
    agent_rows = cursor.fetchall()

    if not agent_rows:
        inquiry_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()

        cursor.execute("""
            INSERT INTO inquiries (
                id, created_at, shipment_details, criteria_weights,
                ranked_agents, shortlist_size, status, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            inquiry_id, now,
            json.dumps(inquiry.shipmentDetails.dict()),
            json.dumps(inquiry.criteriaWeights.dict()),
            json.dumps([]), inquiry.shortlistSize, 'draft', now
        ))

        conn.commit()
        conn.close()

        return Inquiry(
            id=inquiry_id, createdAt=now,
            shipmentDetails=inquiry.shipmentDetails,
            criteriaWeights=inquiry.criteriaWeights,
            rankedAgents=[], shortlistSize=inquiry.shortlistSize,
            status='draft'
        )

    agents = []
    for row in agent_rows:
        agents.append({
            'id': row[0], 'name': row[1], 'country': row[2], 'city': row[3],
            'cost_competitiveness': row[4], 'on_time_delivery': row[5],
            'reliability': row[6], 'transparency': row[7],
            'service_quality': row[8], 'flexibility_communication': row[9],
            'automation_enabled': row[10], 'created_at': row[12],
            'last_updated': row[13]
        })

    ranked = calculate_topsis(agents, inquiry.criteriaWeights.dict())

    for idx, agent in enumerate(ranked):
        agent['isShortlisted'] = idx < inquiry.shortlistSize

    inquiry_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    ranked_agents = []
    for agent_dict in ranked:
        topsis_data = {
            'topsisScore': agent_dict['topsisScore'],
            'rank': agent_dict['rank'],
            'isShortlisted': agent_dict['isShortlisted'],
            'topContributingCriteria': agent_dict['topContributingCriteria'],
            'strengths': agent_dict['strengths'],
            'riskNotes': agent_dict['riskNotes']
        }
        ranked_agents.append(convert_agent_to_ranked(agent_dict, topsis_data))

    cursor.execute("""
        INSERT INTO inquiries (
            id, created_at, shipment_details, criteria_weights,
            ranked_agents, shortlist_size, status, last_updated
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        inquiry_id, now,
        json.dumps(inquiry.shipmentDetails.dict()),
        json.dumps(inquiry.criteriaWeights.dict()),
        json.dumps([agent.dict() for agent in ranked_agents]),
        inquiry.shortlistSize, 'completed', now
    ))

    conn.commit()
    conn.close()

    return Inquiry(
        id=inquiry_id, createdAt=now,
        shipmentDetails=inquiry.shipmentDetails,
        criteriaWeights=inquiry.criteriaWeights,
        rankedAgents=ranked_agents,
        shortlistSize=inquiry.shortlistSize,
        status='completed'
    )


@app.post("/inquiries/preview", response_model=List[RankedAgent])
async def preview_ranking(inquiry: InquiryCreate):
    """Preview rankings"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents")
    agent_rows = cursor.fetchall()
    conn.close()

    if not agent_rows:
        return []

    agents = []
    for row in agent_rows:
        agents.append({
            'id': row[0], 'name': row[1], 'country': row[2], 'city': row[3],
            'cost_competitiveness': row[4], 'on_time_delivery': row[5],
            'reliability': row[6], 'transparency': row[7],
            'service_quality': row[8], 'flexibility_communication': row[9],
            'automation_enabled': row[10], 'created_at': row[12],
            'last_updated': row[13]
        })

    ranked = calculate_topsis(agents, inquiry.criteriaWeights.dict())

    for idx, agent in enumerate(ranked):
        agent['isShortlisted'] = idx < inquiry.shortlistSize

    ranked_agents = []
    for agent_dict in ranked:
        topsis_data = {
            'topsisScore': agent_dict['topsisScore'],
            'rank': agent_dict['rank'],
            'isShortlisted': agent_dict['isShortlisted'],
            'topContributingCriteria': agent_dict['topContributingCriteria'],
            'strengths': agent_dict['strengths'],
            'riskNotes': agent_dict['riskNotes']
        }
        ranked_agents.append(convert_agent_to_ranked(agent_dict, topsis_data))

    return ranked_agents


# ============================================================================
# FEEDBACK ENDPOINTS (WITH AUTO-RATING UPDATE)
# ============================================================================

def feedback_from_row(row: tuple) -> Feedback:
    """Convert database row to Feedback model"""
    return Feedback(
        id=row[0],
        agentId=row[1],
        agentName=row[2],
        mode=row[3],
        incoterm=row[4],
        route=row[5],
        date=row[6],
        incidentFlags=IncidentFlags(
            delay=bool(row[7]),
            damage=bool(row[8]),
            billingIssues=bool(row[9]),
            communicationIssues=bool(row[10]),
            documentationIssues=bool(row[11]),
            missedCutoff=bool(row[12])
        ),
        detailedComment=row[13],
        calculatedRatings=json.loads(row[14]) if row[14] else None,
        sentimentScore=row[15],
        createdAt=row[16],
        updatedAt=row[17]
    )


@app.post("/feedbacks", response_model=dict, status_code=201)
async def create_feedback(feedback: FeedbackCreate):
    """
    Create feedback and AUTOMATICALLY UPDATE agent ratings
    Uses Enhanced Rating System with sentiment analysis
    """
    conn = get_db()
    cursor = conn.cursor()

    # Verify agent exists
    cursor.execute("SELECT name FROM agents WHERE id = ?", (feedback.agentId,))
    agent_row = cursor.fetchone()

    if not agent_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    agent_name = agent_row[0]

    # Prepare feedback data
    feedback_data = {
        'mode': feedback.mode,
        'incoterm': feedback.incoterm,
        'route': feedback.route,
        'date': feedback.date,
        'incident_flags': feedback.incidentFlags.dict(),
        'detailed_comment': feedback.detailedComment
    }

    # Calculate ratings and update agent
    calculated_ratings, sentiment_score, rating_changes = \
        update_agent_ratings_from_feedback(cursor, feedback.agentId, feedback_data)

    # Insert feedback
    feedback_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    cursor.execute("""
        INSERT INTO feedbacks (
            id, agent_id, agent_name, mode, incoterm, route, date,
            delay, damage, billing_issues, communication_issues,
            documentation_issues, missed_cutoff, detailed_comment,
            calculated_ratings, sentiment_score,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        feedback_id, feedback.agentId, agent_name,
        feedback.mode, feedback.incoterm, feedback.route, feedback.date,
        1 if feedback.incidentFlags.delay else 0,
        1 if feedback.incidentFlags.damage else 0,
        1 if feedback.incidentFlags.billingIssues else 0,
        1 if feedback.incidentFlags.communicationIssues else 0,
        1 if feedback.incidentFlags.documentationIssues else 0,
        1 if feedback.incidentFlags.missedCutoff else 0,
        feedback.detailedComment,
        json.dumps(calculated_ratings),
        sentiment_score,
        now, now
    ))

    # Update feedback_id in rating history
    cursor.execute("""
        UPDATE rating_history
        SET feedback_id = ?
        WHERE agent_id = ? AND changed_at = (
            SELECT MAX(changed_at) FROM rating_history WHERE agent_id = ?
        )
    """, (feedback_id, feedback.agentId, feedback.agentId))

    conn.commit()
    conn.close()

    return {
        "message": "Feedback saved and agent ratings updated",
        "feedbackId": feedback_id,
        "calculatedRatings": calculated_ratings,
        "sentimentScore": sentiment_score,
        "ratingChanges": rating_changes
    }


@app.get("/feedbacks", response_model=List[Feedback])
async def get_all_feedbacks(
        skip: int = 0,
        limit: int = 100,
        agent_id: Optional[str] = None,
        mode: Optional[str] = None
):
    """Get all feedbacks"""
    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM feedbacks WHERE 1=1"
    params = []

    if agent_id:
        query += " AND agent_id = ?"
        params.append(agent_id)

    if mode:
        query += " AND mode = ?"
        params.append(mode)

    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [feedback_from_row(row) for row in rows]


@app.get("/feedbacks/agent/{agent_id}", response_model=List[Feedback])
async def get_agent_feedbacks(agent_id: str, skip: int = 0, limit: int = 50):
    """Get agent feedbacks"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Agent not found")

    cursor.execute("""
        SELECT * FROM feedbacks
        WHERE agent_id = ?
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    """, (agent_id, limit, skip))

    rows = cursor.fetchall()
    conn.close()

    return [feedback_from_row(row) for row in rows]


@app.get("/feedbacks/{feedback_id}", response_model=Feedback)
async def get_feedback_by_id(feedback_id: str):
    """Get feedback by ID"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM feedbacks WHERE id = ?", (feedback_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Feedback not found")

    return feedback_from_row(row)


@app.delete("/feedbacks/{feedback_id}", status_code=204)
async def delete_feedback(feedback_id: str):
    """Delete feedback"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM feedbacks WHERE id = ?", (feedback_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Feedback not found")

    cursor.execute("DELETE FROM feedbacks WHERE id = ?", (feedback_id,))
    conn.commit()
    conn.close()


@app.get("/feedbacks/stats/summary")
async def get_feedback_stats():
    """Get feedback statistics"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM feedbacks")
    total = cursor.fetchone()[0]

    cursor.execute("""
        SELECT agent_id, agent_name, COUNT(*) as count
        FROM feedbacks
        GROUP BY agent_id
        ORDER BY count DESC
        LIMIT 10
    """)
    by_agent = [
        {"agentId": row[0], "agentName": row[1], "count": row[2]}
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            SUM(delay) as delays,
            SUM(damage) as damages,
            SUM(billing_issues) as billing,
            SUM(communication_issues) as communication,
            SUM(documentation_issues) as documentation,
            SUM(missed_cutoff) as cutoff
        FROM feedbacks
    """)
    incidents = cursor.fetchone()
    incident_dist = {
        "delay": incidents[0] or 0,
        "damage": incidents[1] or 0,
        "billingIssues": incidents[2] or 0,
        "communicationIssues": incidents[3] or 0,
        "documentationIssues": incidents[4] or 0,
        "missedCutoff": incidents[5] or 0
    }

    cursor.execute("""
        SELECT mode, COUNT(*) as count
        FROM feedbacks
        GROUP BY mode
    """)
    mode_dist = {row[0]: row[1] for row in cursor.fetchall()}

    # Average sentiment
    cursor.execute("SELECT AVG(sentiment_score) FROM feedbacks WHERE sentiment_score IS NOT NULL")
    avg_sentiment = cursor.fetchone()[0]

    conn.close()

    return {
        "totalFeedbacks": total,
        "feedbacksByAgent": by_agent,
        "incidentDistribution": incident_dist,
        "modeDistribution": mode_dist,
        "averageSentiment": round(avg_sentiment, 3) if avg_sentiment else 0.0
    }


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 80)
    print("🚀 UNIFIED CARGO SYSTEM API v3.0")
    print("=" * 80)
    print("\n✨ Features:")
    print("  • Agent Management with Auto-Rating Updates")
    print("  • TOPSIS-based Inquiry Ranking")
    print("  • Feedback with Sentiment Analysis")
    print("  • Rating History Tracking (Last 10 Changes)")
    print("\n📦 Agent Management:")
    print("  POST   /agents                       - Create agent")
    print("  GET    /agents                       - List agents")
    print("  GET    /agents/{id}                  - Get agent")
    print("  GET    /agents/{id}/rating-history   - Rating history (NEW!)")
    print("  PUT    /agents/{id}                  - Update agent")
    print("  DELETE /agents/{id}                  - Delete agent")
    print("\n📊 Inquiry/TOPSIS:")
    print("  POST   /inquiries                    - Create & rank")
    print("  POST   /inquiries/preview            - Preview rankings")
    print("\n💬 Feedback (Auto-Updates Ratings):")
    print("  POST   /feedbacks                    - Add feedback → Updates agent ratings!")
    print("  GET    /feedbacks/agent/{id}         - Get agent feedbacks")
    print("  GET    /feedbacks/stats/summary      - Statistics")
    print("\n📖 API Docs: http://localhost:8000/docs")
    print("💾 Database: cargo_system.db")
    print("=" * 80 + "\n")

    uvicorn.run(app, host="0.0.0.0", port=8000)