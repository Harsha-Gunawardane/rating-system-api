"""
Inquiry Management API with TOPSIS Agent Ranking
Suggests best agents based on shipment details and customer priorities
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Literal
from datetime import datetime
import sqlite3
import json
import uuid
import numpy as np

app = FastAPI(
    title="Cargo Inquiry Management API",
    description="Manage inquiries and rank agents using TOPSIS",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "cargo_system.db"


# Pydantic Models

class AgentRatings(BaseModel):
    costCompetitiveness: float
    onTimeDelivery: float
    reliability: float
    transparency: float
    serviceQuality: float
    flexibilityCommunication: float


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


# Database Setup

def init_database():
    """Initialize SQLite database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Agents table (same as before)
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

    conn.commit()
    conn.close()


init_database()


# TOPSIS Calculation

def calculate_topsis(agents: List[dict], weights: dict) -> List[dict]:
    """
    Calculate TOPSIS scores for agents

    Args:
        agents: List of agent dictionaries
        weights: Criteria weights dictionary

    Returns:
        List of agents with TOPSIS scores and rankings
    """
    if not agents:
        return []

    criteria = ['cost_competitiveness', 'on_time_delivery', 'reliability',
                'transparency', 'service_quality', 'flexibility_communication']

    # Extract decision matrix
    matrix = np.array([[agent[c] for c in criteria] for agent in agents])

    # Convert weights to array
    weight_array = np.array([
        weights['costCompetitiveness'],
        weights['onTimeDelivery'],
        weights['reliability'],
        weights['transparency'],
        weights['serviceQuality'],
        weights['flexibilityCommunication']
    ])

    # Normalize the decision matrix
    normalized = matrix / np.sqrt(np.sum(matrix ** 2, axis=0))

    # Apply weights
    weighted = normalized * weight_array

    # Determine ideal and negative-ideal solutions
    ideal_best = np.max(weighted, axis=0)
    ideal_worst = np.min(weighted, axis=0)

    # Calculate distances
    dist_best = np.sqrt(np.sum((weighted - ideal_best) ** 2, axis=1))
    dist_worst = np.sqrt(np.sum((weighted - ideal_worst) ** 2, axis=1))

    # Calculate TOPSIS scores
    scores = dist_worst / (dist_best + dist_worst)

    # Add scores and rankings to agents
    ranked_agents = []
    for idx, agent in enumerate(agents):
        agent_copy = agent.copy()
        agent_copy['topsisScore'] = float(scores[idx])
        ranked_agents.append(agent_copy)

    # Sort by TOPSIS score (descending)
    ranked_agents.sort(key=lambda x: x['topsisScore'], reverse=True)

    # Assign ranks and analyze
    for rank, agent in enumerate(ranked_agents, 1):
        agent['rank'] = rank

        # Find top contributing criteria
        agent_scores = weighted[agents.index(next(a for a in agents if a['id'] == agent['id']))]
        top_indices = np.argsort(agent_scores)[-3:][::-1]

        criteria_labels = {
            'cost_competitiveness': 'Cost Competitiveness',
            'on_time_delivery': 'On-Time Delivery',
            'reliability': 'Reliability',
            'transparency': 'Transparency',
            'service_quality': 'Service Quality',
            'flexibility_communication': 'Flexibility & Communication'
        }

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


# API Endpoints

@app.get("/")
async def root():
    return {
        "status": "running",
        "message": "Cargo Inquiry Management API",
        "version": "1.0.0"
    }


@app.post("/inquiries", response_model=Inquiry, status_code=201)
async def create_inquiry(inquiry: InquiryCreate):
    """
    Create new inquiry and rank agents using TOPSIS
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Get all agents
    cursor.execute("SELECT * FROM agents")
    agent_rows = cursor.fetchall()

    if not agent_rows:
        conn.close()
        raise HTTPException(status_code=404, detail="No agents found in database")

    # Convert to dict format
    agents = []
    for row in agent_rows:
        agents.append({
            'id': row[0],
            'name': row[1],
            'country': row[2],
            'city': row[3],
            'cost_competitiveness': row[4],
            'on_time_delivery': row[5],
            'reliability': row[6],
            'transparency': row[7],
            'service_quality': row[8],
            'flexibility_communication': row[9],
            'automation_enabled': row[10],
            'created_at': row[11],
            'last_updated': row[12]
        })

    # Calculate TOPSIS rankings
    ranked = calculate_topsis(agents, inquiry.criteriaWeights.dict())

    # Mark shortlisted agents
    for idx, agent in enumerate(ranked):
        agent['isShortlisted'] = idx < inquiry.shortlistSize

    # Create inquiry
    inquiry_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    # Convert to RankedAgent models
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

    # Save to database
    cursor.execute("""
        INSERT INTO inquiries (
            id, created_at, shipment_details, criteria_weights,
            ranked_agents, shortlist_size, status, last_updated
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        inquiry_id,
        now,
        json.dumps(inquiry.shipmentDetails.dict()),
        json.dumps(inquiry.criteriaWeights.dict()),
        json.dumps([agent.dict() for agent in ranked_agents]),
        inquiry.shortlistSize,
        'completed',
        now
    ))

    conn.commit()
    conn.close()

    return Inquiry(
        id=inquiry_id,
        createdAt=now,
        shipmentDetails=inquiry.shipmentDetails,
        criteriaWeights=inquiry.criteriaWeights,
        rankedAgents=ranked_agents,
        shortlistSize=inquiry.shortlistSize,
        status='completed'
    )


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
        id=row[0],
        createdAt=row[1],
        shipmentDetails=ShipmentDetails(**json.loads(row[2])),
        criteriaWeights=CriteriaWeights(**json.loads(row[3])),
        rankedAgents=[RankedAgent(**agent) for agent in json.loads(row[4])],
        shortlistSize=row[5],
        status=row[6]
    )


@app.put("/inquiries/{inquiry_id}", response_model=Inquiry)
async def update_inquiry(inquiry_id: str, updates: InquiryUpdate):
    """Update an existing inquiry"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check exists
    cursor.execute("SELECT * FROM inquiries WHERE id = ?", (inquiry_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Inquiry not found")

    # Get current data
    current_shipment = json.loads(row[2])
    current_weights = json.loads(row[3])
    current_ranked = json.loads(row[4])
    current_shortlist = row[5]
    current_status = row[6]

    # Apply updates
    if updates.shipmentDetails:
        current_shipment = updates.shipmentDetails.dict()
    if updates.criteriaWeights:
        current_weights = updates.criteriaWeights.dict()
    if updates.shortlistSize:
        current_shortlist = updates.shortlistSize
        # Re-mark shortlisted
        for idx, agent in enumerate(current_ranked):
            agent['isShortlisted'] = idx < current_shortlist
    if updates.status:
        current_status = updates.status

    # If weights changed, recalculate rankings
    if updates.criteriaWeights:
        # Get agents and recalculate
        cursor.execute("SELECT * FROM agents")
        agent_rows = cursor.fetchall()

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

    # Update database
    cursor.execute("""
        UPDATE inquiries
        SET shipment_details = ?,
            criteria_weights = ?,
            ranked_agents = ?,
            shortlist_size = ?,
            status = ?,
            last_updated = ?
        WHERE id = ?
    """, (
        json.dumps(current_shipment),
        json.dumps(current_weights),
        json.dumps(current_ranked),
        current_shortlist,
        current_status,
        datetime.utcnow().isoformat(),
        inquiry_id
    ))

    conn.commit()
    conn.close()

    # Fetch and return updated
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


@app.post("/inquiries/preview", response_model=List[RankedAgent])
async def preview_ranking(inquiry: InquiryCreate):
    """
    Preview agent rankings without saving inquiry
    Useful for adjusting weights before finalizing
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM agents")
    agent_rows = cursor.fetchall()
    conn.close()

    if not agent_rows:
        raise HTTPException(status_code=404, detail="No agents found")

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

    # Most common routes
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


if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 60)
    print("🚀 Cargo Inquiry Management API")
    print("=" * 60)
    print("\n📋 Features:")
    print("  • TOPSIS agent ranking")
    print("  • Automatic shortlist generation")
    print("  • Criteria weight optimization")
    print("  • Preview rankings before saving")
    print("\n📖 API Documentation: http://localhost:8001/docs")
    print("💾 Database: cargo_system.db\n")

    uvicorn.run(app, host="0.0.0.0", port=8001)