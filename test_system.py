"""
Test Script for Cargo Rating System
Demonstrates all functionality
"""

import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"


def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def test_create_agents():
    """Test creating cargo agents"""
    print_section("1. Creating Test Agents")

    agents = [
        {
            "agent_id": "AGENT_MAERSK_001",
            "agent_name": "John Smith",
            "company": "Maersk Line",
            "email": "john.smith@maersk.com",
            "phone": "+1-555-0101"
        },
        {
            "agent_id": "AGENT_MSC_002",
            "agent_name": "Sarah Johnson",
            "company": "MSC Shipping",
            "email": "sarah.j@msc.com",
            "phone": "+1-555-0102"
        },
        {
            "agent_id": "AGENT_CMA_003",
            "agent_name": "Mike Chen",
            "company": "CMA CGM",
            "email": "m.chen@cmacgm.com",
            "phone": "+1-555-0103"
        }
    ]

    for agent in agents:
        try:
            response = requests.post(f"{BASE_URL}/agents/", json=agent)
            if response.status_code == 200:
                print(f"✅ Created: {agent['agent_name']} ({agent['agent_id']})")
            else:
                print(f"⚠️  {agent['agent_name']}: {response.json()['detail']}")
        except Exception as e:
            print(f"❌ Error: {e}")


def test_submit_reviews():
    """Test submitting reviews"""
    print_section("2. Submitting Test Reviews")

    reviews = [
        # Perfect shipment for MAERSK
        {
            "agent_id": "AGENT_MAERSK_001",
            "mode": "FCL",
            "incoterm": "FOB",
            "route": "Shanghai-Rotterdam",
            "date": "2024-01-15",
            "incident_flags": {
                "delay": False,
                "damage": False,
                "billing_issues": False,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            }
        },
        # Another perfect for MAERSK
        {
            "agent_id": "AGENT_MAERSK_001",
            "mode": "FCL",
            "incoterm": "CIF",
            "route": "Singapore-Hamburg",
            "date": "2024-01-20",
            "incident_flags": {
                "delay": False,
                "damage": False,
                "billing_issues": False,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            }
        },
        # Problematic shipment for MSC
        {
            "agent_id": "AGENT_MSC_002",
            "mode": "LCL",
            "incoterm": "DDP",
            "route": "Hong Kong-Los Angeles",
            "date": "2024-01-18",
            "incident_flags": {
                "delay": True,
                "damage": True,
                "billing_issues": False,
                "communication_issues": True,
                "documentation_issues": False,
                "missed_cutoff": False
            }
        },
        # Another bad one for MSC
        {
            "agent_id": "AGENT_MSC_002",
            "mode": "FCL",
            "incoterm": "FOB",
            "route": "Dubai-New York",
            "date": "2024-01-22",
            "incident_flags": {
                "delay": True,
                "damage": False,
                "billing_issues": True,
                "communication_issues": True,
                "documentation_issues": True,
                "missed_cutoff": True
            }
        },
        # Mixed for CMA
        {
            "agent_id": "AGENT_CMA_003",
            "mode": "AIR",
            "incoterm": "EXW",
            "route": "Frankfurt-Tokyo",
            "date": "2024-01-25",
            "incident_flags": {
                "delay": False,
                "damage": False,
                "billing_issues": True,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            }
        }
    ]

    for i, review in enumerate(reviews, 1):
        response = requests.post(f"{BASE_URL}/reviews/", json=review)
        if response.status_code == 200:
            data = response.json()
            print(f"\n✅ Review #{i} - {review['agent_id']}")
            print(f"   Route: {review['route']}")
            incidents = [k for k, v in review['incident_flags'].items() if v]
            print(f"   Incidents: {', '.join(incidents) if incidents else 'None'}")
            print(f"   Overall Rating: {data['updated_overall_rating']}/5.0")
        else:
            print(f"\n❌ Review #{i} failed: {response.json()}")


def test_get_agent_stats():
    """Test retrieving agent statistics"""
    print_section("3. Agent Statistics & Rankings")

    response = requests.get(f"{BASE_URL}/agents/")
    if response.status_code == 200:
        agents = response.json()

        print(f"\n{'Rank':<6} {'Agent Name':<20} {'Company':<20} {'Reviews':<10} {'Rating'}")
        print("-" * 80)

        for i, agent in enumerate(agents, 1):
            stars = "⭐" * int(agent['overall_rating'])
            print(f"{i:<6} {agent['agent_name']:<20} {agent['company'] or 'N/A':<20} "
                  f"{agent['total_reviews']:<10} {stars} {agent['overall_rating']}/5.0")


def test_detailed_agent_view():
    """Test detailed agent view"""
    print_section("4. Detailed Agent Performance")

    agent_id = "AGENT_MAERSK_001"

    # Get stats
    response = requests.get(f"{BASE_URL}/agents/{agent_id}")
    if response.status_code == 200:
        data = response.json()

        print(f"\nAgent: {data['agent_name']} ({data['agent_id']})")
        print(f"Total Reviews: {data['total_reviews']}")
        print(f"Overall Rating: {data['overall_rating']}/5.0\n")

        print("Detailed Ratings:")
        for criterion, rating in data['ratings'].items():
            bar = "█" * int(rating * 4)
            print(f"  {criterion:>15}: {bar:<20} {rating}/5.0")

        if data['incident_counts']:
            print("\nIncident History:")
            for incident, count in data['incident_counts'].items():
                print(f"  {incident:>20}: {count}")


def test_rating_preview():
    """Test rating calculation preview"""
    print_section("5. Rating Preview (Before Submitting)")

    test_review = {
        "agent_id": "TEST",
        "mode": "TRUCK",
        "incoterm": "DAP",
        "route": "Berlin-Warsaw",
        "date": "2024-02-01",
        "incident_flags": {
            "delay": True,
            "damage": False,
            "billing_issues": False,
            "communication_issues": True,
            "documentation_issues": False,
            "missed_cutoff": False
        }
    }

    response = requests.post(f"{BASE_URL}/reviews/calculate", json=test_review)
    if response.status_code == 200:
        data = response.json()

        print(f"\nScenario: {test_review['mode']} shipment on {test_review['route']}")
        incidents = [k for k, v in test_review['incident_flags'].items() if v]
        print(f"Incidents: {', '.join(incidents)}")

        print("\nPredicted Ratings:")
        for criterion, rating in data['ratings'].items():
            stars = "⭐" * int(rating) if rating >= 2 else "💔"
            print(f"  {criterion:>15}: {stars} {rating}/5.0")


def run_all_tests():
    """Run all tests"""
    print("\n" + "#" * 60)
    print("# CARGO RATING SYSTEM - COMPREHENSIVE TEST")
    print("#" * 60)

    try:
        # Health check
        response = requests.get(BASE_URL)
        if response.status_code != 200:
            print("❌ API is not running!")
            print("   Start it with: python api.py")
            return

        print("\n✅ API is running")

        # Run tests
        test_create_agents()
        test_submit_reviews()
        test_get_agent_stats()
        test_detailed_agent_view()
        test_rating_preview()

        print("\n" + "=" * 60)
        print("✅ ALL TESTS COMPLETED!")
        print("=" * 60)
        print("\n📖 View interactive docs at: http://localhost:8000/docs")

    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to API!")
        print("   Make sure the API is running: python api.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    run_all_tests()