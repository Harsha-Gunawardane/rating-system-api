"""
Cargo System API - Unified Agent & Inquiry Management
Complete CRUD for agents + TOPSIS-based inquiry ranking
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

app = FastAPI(
    title="Cargo System API",
    description="Unified API for agent management and inquiry ranking using TOPSIS",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "cargo_system.db"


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


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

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
    detailedComment: str = Field(..., min_length=10, description="Detailed feedback comment")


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
    createdAt: str
    updatedAt: str


class FeedbackStats(BaseModel):
    totalFeedbacks: int
    feedbacksByAgent: List[dict]
    incidentDistribution: dict
    modeDistribution: dict


# ============================================================================
# DATABASE SETUP
# ============================================================================

def init_database():
    """Initialize SQLite database with both tables"""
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

    # Feedback table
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
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE
            )
        """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_agent ON feedbacks(agent_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_date ON feedbacks(created_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_mode ON feedbacks(mode)")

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
        createdAt=row[11],
        lastUpdated=row[12]
    )


def calculate_topsis(agents: List[dict], weights: dict) -> List[dict]:
    """
    Calculate TOPSIS scores for agents with NaN handling

    FIXED: Handles edge cases that cause NaN:
    - Division by zero
    - All identical ratings
    - Zero weights
    - Single agent
    """
    if not agents:
        return []

    # Handle single agent case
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

    # Extract decision matrix
    matrix = np.array([[agent[c] for c in criteria] for agent in agents], dtype=float)

    # Convert weights to array
    weight_array = np.array([
        weights['costCompetitiveness'],
        weights['onTimeDelivery'],
        weights['reliability'],
        weights['transparency'],
        weights['serviceQuality'],
        weights['flexibilityCommunication']
    ], dtype=float)

    # Normalize weights to ensure they sum to 1
    weight_sum = np.sum(weight_array)
    if weight_sum > 0:
        weight_array = weight_array / weight_sum
    else:
        # If all weights are 0, use equal weights
        weight_array = np.ones(6, dtype=float) / 6.0

    # Normalize the decision matrix
    # Add small epsilon to avoid division by zero
    epsilon = 1e-10
    col_sums = np.sqrt(np.sum(matrix ** 2, axis=0))
    col_sums = np.where(col_sums < epsilon, epsilon, col_sums)
    normalized = matrix / col_sums

    # Apply weights
    weighted = normalized * weight_array

    # Determine ideal and negative-ideal solutions
    ideal_best = np.max(weighted, axis=0)
    ideal_worst = np.min(weighted, axis=0)

    # Calculate distances
    dist_best = np.sqrt(np.sum((weighted - ideal_best) ** 2, axis=1))
    dist_worst = np.sqrt(np.sum((weighted - ideal_worst) ** 2, axis=1))

    # Calculate TOPSIS scores
    # Add epsilon to avoid division by zero
    denominator = dist_best + dist_worst
    denominator = np.where(denominator < epsilon, epsilon, denominator)
    scores = dist_worst / denominator

    # Replace any NaN or inf values with 0.5 (neutral score)
    scores = np.nan_to_num(scores, nan=0.5, posinf=0.5, neginf=0.5)

    # Ensure scores are in valid range [0, 1]
    scores = np.clip(scores, 0.0, 1.0)

    # Create ranked agents list
    ranked_agents = []
    for idx, agent in enumerate(agents):
        agent_copy = agent.copy()
        agent_copy['topsisScore'] = float(scores[idx])
        ranked_agents.append(agent_copy)

    # Sort by TOPSIS score (descending)
    ranked_agents.sort(key=lambda x: x['topsisScore'], reverse=True)

    # Criteria labels for human-readable output
    criteria_labels = {
        'cost_competitiveness': 'Cost Competitiveness',
        'on_time_delivery': 'On-Time Delivery',
        'reliability': 'Reliability',
        'transparency': 'Transparency',
        'service_quality': 'Service Quality',
        'flexibility_communication': 'Flexibility & Communication'
    }

    # Assign ranks and analyze contributions
    for rank, agent in enumerate(ranked_agents, 1):
        agent['rank'] = rank

        # Find top contributing criteria
        # Get the index of this agent in original agents list
        orig_idx = next(i for i, a in enumerate(agents) if a['id'] == agent['id'])
        agent_scores = weighted[orig_idx]

        # Get top 3 criteria
        top_indices = np.argsort(agent_scores)[-3:][::-1]
        agent['topContributingCriteria'] = [
            criteria_labels[criteria[i]] for i in top_indices
        ]

        # Identify strengths (ratings >= 4.0)
        strengths = []
        for c, label in criteria_labels.items():
            if agent[c] >= 4.0:
                strengths.append(f"{label}: {agent[c]:.1f}/5.0")
        agent['strengths'] = strengths

        # Identify risks (ratings < 3.0)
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
        "message": "Cargo System API - Unified Agent & Inquiry Management",
        "version": "2.0.0",
        "endpoints": {
            "agents": "/agents",
            "inquiries": "/inquiries",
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
                automation_enabled, created_at, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            agent_id, agent.name, agent.country, agent.city,
            agent.ratings.costCompetitiveness, agent.ratings.onTimeDelivery,
            agent.ratings.reliability, agent.ratings.transparency,
            agent.ratings.serviceQuality, agent.ratings.flexibilityCommunication,
            1 if agent.automationEnabled else 0, now, now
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
    """Get all agents with optional filtering"""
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
    """Get a specific agent by ID"""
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
    """Update an existing agent"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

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
    conn.commit()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()

    return agent_from_row(row)


@app.patch("/agents/{agent_id}/automation", response_model=Agent)
async def toggle_automation(agent_id: str, enabled: bool):
    """Toggle automation for a specific agent"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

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
    """Delete an agent"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM agents WHERE id = ?", (agent_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Agent with ID {agent_id} not found")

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
            "averageRatings": {
                "costCompetitiveness": 0, "onTimeDelivery": 0,
                "reliability": 0, "transparency": 0,
                "serviceQuality": 0, "flexibilityCommunication": 0
            },
            "overallAverageRating": 0,
            "topAgents": []
        }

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
        "overallAverageRating": round(sum(r or 0 for r in avg_ratings) / 6, 2),
        "topAgents": top_agents
    }


@app.get("/agents/search/{query}")
async def search_agents(query: str):
    """Search agents by name, country, or city"""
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
# INQUIRY ENDPOINTS
# ============================================================================

@app.post("/inquiries", response_model=Inquiry, status_code=201)
async def create_inquiry(inquiry: InquiryCreate):
    """Create new inquiry and rank agents using TOPSIS"""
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
            'automation_enabled': row[10], 'created_at': row[11],
            'last_updated': row[12]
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
    """Preview agent rankings without saving inquiry"""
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
            'automation_enabled': row[10], 'created_at': row[11],
            'last_updated': row[12]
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
            id=row[0], createdAt=row[1],
            shipmentDetails=ShipmentDetails(**json.loads(row[2])),
            criteriaWeights=CriteriaWeights(**json.loads(row[3])),
            rankedAgents=[RankedAgent(**agent) for agent in json.loads(row[4])],
            shortlistSize=row[5], status=row[6]
        ))

    return inquiries


@app.get("/inquiries/{inquiry_id}", response_model=Inquiry)
async def get_inquiry_by_id(inquiry_id: str):
    """Get specific inquiry by ID"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM inquiries WHERE id = ?", (inquiry_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    return Inquiry(
        id=row[0], createdAt=row[1],
        shipmentDetails=ShipmentDetails(**json.loads(row[2])),
        criteriaWeights=CriteriaWeights(**json.loads(row[3])),
        rankedAgents=[RankedAgent(**agent) for agent in json.loads(row[4])],
        shortlistSize=row[5], status=row[6]
    )


@app.put("/inquiries/{inquiry_id}", response_model=Inquiry)
async def update_inquiry(inquiry_id: str, updates: InquiryUpdate):
    """Update an existing inquiry"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM inquiries WHERE id = ?", (inquiry_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Inquiry not found")

    current_shipment = json.loads(row[2])
    current_weights = json.loads(row[3])
    current_ranked = json.loads(row[4])
    current_shortlist = row[5]
    current_status = row[6]

    if updates.shipmentDetails:
        current_shipment = updates.shipmentDetails.dict()
    if updates.criteriaWeights:
        current_weights = updates.criteriaWeights.dict()
    if updates.shortlistSize:
        current_shortlist = updates.shortlistSize
        for idx, agent in enumerate(current_ranked):
            agent['isShortlisted'] = idx < current_shortlist
    if updates.status:
        current_status = updates.status

    if updates.criteriaWeights:
        cursor.execute("SELECT * FROM agents")
        agent_rows = cursor.fetchall()

        if agent_rows:
            agents = []
            for a_row in agent_rows:
                agents.append({
                    'id': a_row[0], 'name': a_row[1], 'country': a_row[2], 'city': a_row[3],
                    'cost_competitiveness': a_row[4], 'on_time_delivery': a_row[5],
                    'reliability': a_row[6], 'transparency': a_row[7],
                    'service_quality': a_row[8], 'flexibility_communication': a_row[9],
                    'automation_enabled': a_row[10], 'created_at': a_row[11],
                    'last_updated': a_row[12]
                })

            ranked = calculate_topsis(agents, current_weights)
            for idx, agent in enumerate(ranked):
                agent['isShortlisted'] = idx < current_shortlist

            current_ranked = ranked

    cursor.execute("""
        UPDATE inquiries
        SET shipment_details = ?, criteria_weights = ?,
            ranked_agents = ?, shortlist_size = ?,
            status = ?, last_updated = ?
        WHERE id = ?
    """, (
        json.dumps(current_shipment), json.dumps(current_weights),
        json.dumps(current_ranked), current_shortlist,
        current_status, datetime.utcnow().isoformat(), inquiry_id
    ))

    conn.commit()
    conn.close()

    return await get_inquiry_by_id(inquiry_id)


@app.delete("/inquiries/{inquiry_id}", status_code=204)
async def delete_inquiry(inquiry_id: str):
    """Delete an inquiry"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM inquiries WHERE id = ?", (inquiry_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Inquiry not found")

    cursor.execute("DELETE FROM inquiries WHERE id = ?", (inquiry_id,))
    conn.commit()
    conn.close()


@app.get("/inquiries/stats/summary")
async def get_inquiry_stats():
    """Get inquiry statistics"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM inquiries")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM inquiries WHERE status = 'completed'")
    completed = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM inquiries WHERE status = 'draft'")
    drafts = cursor.fetchone()[0]

    cursor.execute("""
        SELECT shipment_details, COUNT(*) as count
        FROM inquiries
        GROUP BY shipment_details
        ORDER BY count DESC
        LIMIT 5
    """)

    routes = []
    for row in cursor.fetchall():
        details = json.loads(row[0])
        routes.append({
            "route": f"{details['origin']} → {details['destination']}",
            "count": row[1]
        })

    conn.close()

    return {
        "totalInquiries": total,
        "completed": completed,
        "drafts": drafts,
        "topRoutes": routes
    }


# ============================================================================
# FEEDBACKS
# ============================================================================

def get_agent_name(agent_id: str) -> str:
    """Get agent name from ID"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM agents WHERE id = ?", (agent_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else "Unknown Agent"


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
        createdAt=row[14],
        updatedAt=row[15]
    )


@app.post("/feedbacks", response_model=Feedback, status_code=201)
async def create_feedback(feedback: FeedbackCreate):
    """
    Create new feedback for an agent
    This data will be used for ML model training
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
    feedback_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    try:
        cursor.execute("""
            INSERT INTO feedbacks (
                id, agent_id, agent_name, mode, incoterm, route, date,
                delay, damage, billing_issues, communication_issues,
                documentation_issues, missed_cutoff, detailed_comment,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            now, now
        ))

        conn.commit()

        cursor.execute("SELECT * FROM feedbacks WHERE id = ?", (feedback_id,))
        row = cursor.fetchone()

        return feedback_from_row(row)

    except sqlite3.IntegrityError as e:
        raise HTTPException(status_code=400, detail=f"Database error: {str(e)}")
    finally:
        conn.close()


@app.get("/feedbacks", response_model=List[Feedback])
async def get_all_feedbacks(
        skip: int = 0,
        limit: int = 100,
        agent_id: Optional[str] = None,
        mode: Optional[str] = None
):
    """Get all feedbacks with optional filtering"""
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
    """Get all feedbacks for a specific agent"""
    conn = get_db()
    cursor = conn.cursor()

    # Verify agent exists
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
    """Get specific feedback by ID"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM feedbacks WHERE id = ?", (feedback_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Feedback not found")

    return feedback_from_row(row)


@app.put("/feedbacks/{feedback_id}", response_model=Feedback)
async def update_feedback(feedback_id: str, updates: FeedbackUpdate):
    """Update an existing feedback"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM feedbacks WHERE id = ?", (feedback_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Feedback not found")

    update_fields = []
    params = []

    if updates.mode is not None:
        update_fields.append("mode = ?")
        params.append(updates.mode)

    if updates.incoterm is not None:
        update_fields.append("incoterm = ?")
        params.append(updates.incoterm)

    if updates.route is not None:
        update_fields.append("route = ?")
        params.append(updates.route)

    if updates.date is not None:
        update_fields.append("date = ?")
        params.append(updates.date)

    if updates.incidentFlags is not None:
        update_fields.extend([
            "delay = ?", "damage = ?", "billing_issues = ?",
            "communication_issues = ?", "documentation_issues = ?",
            "missed_cutoff = ?"
        ])
        params.extend([
            1 if updates.incidentFlags.delay else 0,
            1 if updates.incidentFlags.damage else 0,
            1 if updates.incidentFlags.billingIssues else 0,
            1 if updates.incidentFlags.communicationIssues else 0,
            1 if updates.incidentFlags.documentationIssues else 0,
            1 if updates.incidentFlags.missedCutoff else 0
        ])

    if updates.detailedComment is not None:
        update_fields.append("detailed_comment = ?")
        params.append(updates.detailedComment)

    update_fields.append("updated_at = ?")
    params.append(datetime.utcnow().isoformat())
    params.append(feedback_id)

    query = f"UPDATE feedbacks SET {', '.join(update_fields)} WHERE id = ?"
    cursor.execute(query, params)
    conn.commit()

    cursor.execute("SELECT * FROM feedbacks WHERE id = ?", (feedback_id,))
    row = cursor.fetchone()
    conn.close()

    return feedback_from_row(row)


@app.delete("/feedbacks/{feedback_id}", status_code=204)
async def delete_feedback(feedback_id: str):
    """Delete a feedback"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM feedbacks WHERE id = ?", (feedback_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Feedback not found")

    cursor.execute("DELETE FROM feedbacks WHERE id = ?", (feedback_id,))
    conn.commit()
    conn.close()


@app.get("/feedbacks/stats/summary", response_model=FeedbackStats)
async def get_feedback_stats():
    """Get feedback statistics for analytics"""
    conn = get_db()
    cursor = conn.cursor()

    # Total feedbacks
    cursor.execute("SELECT COUNT(*) FROM feedbacks")
    total = cursor.fetchone()[0]

    # Feedbacks by agent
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

    # Incident distribution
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

    # Mode distribution
    cursor.execute("""
        SELECT mode, COUNT(*) as count
        FROM feedbacks
        GROUP BY mode
    """)
    mode_dist = {row[0]: row[1] for row in cursor.fetchall()}

    conn.close()

    return FeedbackStats(
        totalFeedbacks=total,
        feedbacksByAgent=by_agent,
        incidentDistribution=incident_dist,
        modeDistribution=mode_dist
    )


@app.get("/feedbacks/export/csv")
async def export_feedbacks_csv():
    """
    Export all feedbacks as CSV for ML model training
    Returns CSV string
    """
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM feedbacks ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()

    # Create CSV header
    csv_lines = [
        "id,agent_id,agent_name,mode,incoterm,route,date,delay,damage,"
        "billing_issues,communication_issues,documentation_issues,missed_cutoff,"
        "detailed_comment,created_at,updated_at"
    ]

    # Add data rows
    for row in rows:
        # Escape commas and quotes in comment
        comment = row[13].replace('"', '""')

        csv_lines.append(
            f'"{row[0]}","{row[1]}","{row[2]}","{row[3]}","{row[4]}",'
            f'"{row[5]}","{row[6] or ""}",{row[7]},{row[8]},{row[9]},'
            f'{row[10]},{row[11]},{row[12]},"{comment}","{row[14]}","{row[15]}"'
        )

    return {
        "csv": "\n".join(csv_lines),
        "totalRecords": len(rows)
    }


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 70)
    print("🚀 CARGO SYSTEM API - UNIFIED")
    print("=" * 70)
    print("\n📦 Agent Management:")
    print("  POST   /agents                - Create agent")
    print("  GET    /agents                - List agents")
    print("  GET    /agents/{id}           - Get agent")
    print("  PUT    /agents/{id}           - Update agent")
    print("  DELETE /agents/{id}           - Delete agent")
    print("  GET    /agents/stats/summary  - Statistics")
    print("  GET    /agents/search/{query} - Search")
    print("\n📊 Inquiry Management:")
    print("  POST   /inquiries             - Create inquiry (rank agents)")
    print("  POST   /inquiries/preview     - Preview rankings")
    print("  GET    /inquiries             - List inquiries")
    print("  GET    /inquiries/{id}        - Get inquiry")
    print("  PUT    /inquiries/{id}        - Update inquiry")
    print("  DELETE /inquiries/{id}        - Delete inquiry")
    print("  GET    /inquiries/stats/summary - Statistics")
    print("🚀 Agent Feedback Management API")
    print("=" * 60)
    print("\n📋 Endpoints:")
    print("  POST   /feedbacks              - Create feedback")
    print("  GET    /feedbacks              - List all feedbacks")
    print("  GET    /feedbacks/agent/{id}   - Get agent feedbacks")
    print("  GET    /feedbacks/{id}         - Get feedback by ID")
    print("  PUT    /feedbacks/{id}         - Update feedback")
    print("  DELETE /feedbacks/{id}         - Delete feedback")
    print("  GET    /feedbacks/stats/summary - Get statistics")
    print("  GET    /feedbacks/export/csv   - Export as CSV")
    print("\n📖 API Documentation: http://localhost:8000/docs")
    print("💾 Database: cargo_system.db")
    print("=" * 70 + "\n")

    uvicorn.run(app, host="0.0.0.0", port=8000)
