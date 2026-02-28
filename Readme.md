# Cargo Agent Rating System 🚢

**Production-ready rating system for cargo service agents** — Complete implementation in 2 days!

## 🎯 What This Does

Automatically calculates ratings (1-5 stars) for cargo service agents based on shipment performance:

- ✅ **6 Rating Criteria**: Cost, Reliability, On-Time, Service, Flexibility, Transparency
- ✅ **Incident-Based**: Uses real shipment incidents (delays, damage, billing issues, etc.)
- ✅ **Smart Aggregation**: Running averages across multiple reviews
- ✅ **REST API**: Complete FastAPI implementation with SQLite database
- ✅ **No ML Required**: Rule-based system that's transparent and predictable

## 🚨 Why Not Machine Learning?

**Short answer**: You don't have the right data.

**Long answer**: ML needs historical review data (customer ratings + incidents). Your transportation dataset has shipment tracking, not customer reviews. Training ML on synthetic/fake ratings creates a system that learns your random number generation, not real customer behavior.

**This system uses expert rules** (like "delay = -1.5 stars for on-time rating") which is:
- ✅ Honest and transparent
- ✅ Predictable and debuggable  
- ✅ Deliverable in 2 days
- ✅ Actually works!

## 📁 Project Structure

```
cargo-rating-system/
├── cargo_rating_system.py    # Core rating logic (rule-based)
├── api.py                     # FastAPI REST API
├── test_system.py             # Comprehensive tests
├── requirements.txt           # Python dependencies
├── cargo_ratings.db          # SQLite database (auto-created)
└── README.md                 # This file
```

## 🚀 Quick Start (2-Day Implementation)

### Day 1 Morning: Setup (30 minutes)

```bash
# 1. Install dependencies
pip install fastapi uvicorn pydantic requests sqlite3

# 2. Download the files
# (cargo_rating_system.py, api.py, test_system.py)

# 3. Start the API
python api.py
```

API runs at `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

### Day 1 Afternoon: Integration (2-3 hours)

Test the system:

```bash
# Run comprehensive tests
python test_system.py
```

This will:
1. Create 3 test agents
2. Submit 5 reviews (good and bad shipments)
3. Show agent rankings
4. Display detailed performance metrics

### Day 2: Frontend Integration

Use the API from your frontend:

```javascript
// Submit a review
const review = {
  agent_id: "AGENT_001",
  mode: "FCL",
  incoterm: "FOB", 
  route: "Shanghai-Rotterdam",
  date: "2024-02-05",
  incident_flags: {
    delay: true,
    damage: false,
    billing_issues: false,
    communication_issues: true,
    documentation_issues: false,
    missed_cutoff: false
  }
};

const response = await fetch('http://localhost:8000/reviews/', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify(review)
});

const result = await response.json();
console.log('Updated rating:', result.updated_overall_rating);
console.log('Breakdown:', result.ratings);
```

## 📊 API Endpoints

### Agents

```bash
# Create agent
POST /agents/
{
  "agent_id": "AGENT_001",
  "agent_name": "John Smith",
  "company": "Maersk",
  "email": "john@maersk.com"
}

# Get agent stats
GET /agents/AGENT_001

# List all agents (sorted by rating)
GET /agents/
```

### Reviews

```bash
# Submit review (updates ratings automatically)
POST /reviews/
{
  "agent_id": "AGENT_001",
  "mode": "FCL",
  "incoterm": "FOB",
  "route": "Shanghai-Rotterdam",
  "date": "2024-02-05",
  "incident_flags": {
    "delay": true,
    "damage": false,
    ...
  }
}

# Get agent's review history
GET /reviews/AGENT_001

# Preview ratings (no save)
POST /reviews/calculate
```

## 🎓 How The Rating System Works

### Base Ratings (Perfect Shipment)
All criteria start at 4.0-4.5 stars for perfect service.

### Incident Impacts

Each incident type affects different criteria:

| Incident | On-Time | Reliability | Service | Cost | Transparency | Flexibility |
|----------|---------|-------------|---------|------|--------------|-------------|
| **Delay** | -1.5 ⭐ | -0.8 | -0.5 | 0 | -0.3 | +0.2 |
| **Damage** | -0.3 | -1.2 ⭐ | -1.0 | -0.5 | -0.4 | 0 |
| **Billing Issues** | 0 | -0.4 | -0.6 | -1.0 ⭐ | -1.2 ⭐ | 0 |
| **Communication** | 0 | -0.5 | -1.3 ⭐ | 0 | -1.5 ⭐ | -0.3 |
| **Documentation** | -0.4 | -0.5 | -0.7 | -0.2 | -1.0 ⭐ | 0 |
| **Missed Cutoff** | -1.8 ⭐⭐ | -1.0 | -0.8 | 0 | -0.3 | -0.5 |

⭐ = Major impact on this criterion  
⭐⭐ = Severe impact

### Example Calculation

**Scenario**: FCL shipment with delay + communication issues

```
Base Ratings:
  on_time: 4.5
  service: 4.0
  
After delay (-1.5 on_time, -0.5 service):
  on_time: 3.0
  service: 3.5
  
After communication issues (-1.3 service):
  service: 2.2
  
Final: on_time=3.0, service=2.2
```

### Aggregation

Ratings are updated using running averages:

```
new_avg = old_avg + (new_rating - old_avg) / total_reviews
```

This gives equal weight to all reviews.

## 🔧 Customization

### Adjust Impact Weights

In `cargo_rating_system.py`, modify `self.impact_matrix`:

```python
'delay': {
    'on_time': -2.0,  # Make delays hurt more
    'reliability': -1.0,
    ...
}
```

### Change Overall Rating Formula

In `api.py`, modify weights:

```python
weights = {
    'reliability': 0.30,  # Increase importance
    'on_time': 0.30,
    'service': 0.20,
    'cost': 0.10,
    'transparency': 0.05,
    'flexibility': 0.05
}
```

### Add New Incident Types

1. Add to `IncidentFlags` model in `api.py`
2. Add impact rules in `impact_matrix`
3. Update database schema if needed

## 📈 Future Enhancements

If you later get **real review data** (customer ratings):

### Phase 2: Simple ML (Week 3-4)
- Train regression models on actual customer ratings
- Use incidents as features
- Compare ML predictions vs rule-based

### Phase 3: Advanced ML (Month 2-3)
- Add sentiment analysis from text reviews
- Time-series analysis for trends
- Anomaly detection for suspicious patterns

## 🤔 FAQ

**Q: Why not use your ML code with the logistics dataset?**  
A: That dataset has shipment tracking, not customer reviews. Training ML on fake ratings teaches it nothing useful.

**Q: Is this system accurate?**  
A: As accurate as the business rules. If "delay = -1.5 stars" matches your domain knowledge, then yes. You can tune the weights.

**Q: Can I add ML later?**  
A: Absolutely! Start collecting real reviews, and in 3-6 months you'll have data to train proper ML models.

**Q: How do I deploy this?**  
A: 
- Production: Use PostgreSQL instead of SQLite
- Deploy API with Docker + gunicorn
- Add authentication (JWT tokens)
- Use Redis for caching

**Q: What about missing data?**  
A: The system handles it gracefully with defaults. Mode defaults to TRUCK, incidents default to False.

## 🎯 Success Metrics

Track these to measure system effectiveness:

1. **Review Volume**: Are agents getting reviewed?
2. **Rating Distribution**: Should follow normal curve
3. **Incident Correlation**: Do incidents actually lower ratings?
4. **User Trust**: Do users agree with the ratings?

## 📞 Support

Need help? Check:
- Interactive API docs: `http://localhost:8000/docs`
- Test script: `python test_system.py`
- Code comments in `cargo_rating_system.py`

## ✅ 2-Day Checklist

**Day 1:**
- [ ] Setup Python environment
- [ ] Run test script successfully
- [ ] Understand rating calculation logic
- [ ] Test API with Postman/curl
- [ ] Customize impact weights for your business

**Day 2:**
- [ ] Integrate API with frontend
- [ ] Create agent management UI
- [ ] Build review submission form
- [ ] Display agent ratings
- [ ] Test end-to-end workflow
- [ ] Deploy to staging

---

**Remember**: This is an honest, production-ready solution. It doesn't pretend to be ML when you don't have ML-ready data. Start with rules, collect real data, then upgrade to ML in a few months. 🚀