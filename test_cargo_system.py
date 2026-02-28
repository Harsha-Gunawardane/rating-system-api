"""
Test Suite for Unified Cargo System API
Tests agent management and TOPSIS inquiry ranking
"""

import requests
import json

BASE_URL = "http://localhost:8000"


def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def test_health_checks():
    """Test API health check"""
    print_section("1. Health Check")

    response = requests.get(f"{BASE_URL}/")
    assert response.status_code == 200
    data = response.json()
    print(f"✅ API Status: {data['status']}")
    print(f"   Version: {data['version']}")
    print(f"   Message: {data['message']}")


def create_sample_inquiry():
    """Helper to create a sample inquiry"""
    return {
        "shipmentDetails": {
            "origin": "Shanghai, China",
            "destination": "Colombo, Sri Lanka",
            "direction": "Import",
            "mode": "FCL",
            "cargoType": "General",
            "volume": 25.5,
            "grossWeight": 18000,
            "incoterm": "FOB",
            "urgency": "deadline",
            "deadlineDate": "2024-03-15",
            "notes": "Temperature controlled shipment required"
        },
        "criteriaWeights": {
            "costCompetitiveness": 0.25,
            "onTimeDelivery": 0.30,
            "reliability": 0.20,
            "transparency": 0.10,
            "serviceQuality": 0.10,
            "flexibilityCommunication": 0.05
        },
        "shortlistSize": 3
    }


def test_no_agents_scenario():
    """Test preview and create inquiry when no agents exist"""
    print_section("2. No Agents Scenario")

    # Check if agents exist
    response = requests.get(f"{BASE_URL}/agents")
    agents = response.json()

    if len(agents) > 0:
        print(f"⚠️  Skipping (found {len(agents)} agents in database)")
        return

    print("✅ No agents found - testing graceful handling")

    # Test preview with no agents
    inquiry = create_sample_inquiry()
    response = requests.post(f"{BASE_URL}/inquiries/preview", json=inquiry)

    assert response.status_code == 200
    ranked_agents = response.json()
    assert len(ranked_agents) == 0
    print("✅ Preview returns empty list when no agents")

    # Test create inquiry with no agents
    response = requests.post(f"{BASE_URL}/inquiries", json=inquiry)
    assert response.status_code == 201

    data = response.json()
    assert data['status'] == 'draft'
    assert len(data['rankedAgents']) == 0
    print(f"✅ Inquiry created as draft: {data['id']}")
    print(f"   Status: {data['status']} (no agents to rank)")

    return data['id']


def create_sample_agent():
    """Helper to create a sample agent"""
    return {
        "name": "Test Logistics Ltd",
        "country": "Singapore",
        "city": "Singapore",
        "ratings": {
            "costCompetitiveness": 4.2,
            "onTimeDelivery": 4.5,
            "reliability": 4.3,
            "transparency": 3.8,
            "serviceQuality": 4.0,
            "flexibilityCommunication": 4.1
        },
        "automationEnabled": True
    }


def test_create_agent():
    """Test creating an agent"""
    print_section("3. Creating Sample Agent")

    agent = create_sample_agent()

    response = requests.post(f"{BASE_URL}/agents", json=agent)
    assert response.status_code == 201

    data = response.json()
    print(f"\n✅ Agent created: {data['id']}")
    print(f"   Name: {data['name']}")
    print(f"   Location: {data['city']}, {data['country']}")
    print(f"   Automation: {data['automationEnabled']}")

    return data['id']


def test_preview_ranking():
    """Test preview ranking with agents"""
    print_section("4. Preview Agent Rankings")

    inquiry = create_sample_inquiry()

    response = requests.post(f"{BASE_URL}/inquiries/preview", json=inquiry)

    if response.status_code != 200:
        print(f"\n❌ Error: Status {response.status_code}")
        print(f"Response: {response.text}")

    assert response.status_code == 200

    ranked_agents = response.json()

    print(f"\n✅ Ranked {len(ranked_agents)} agents")

    if len(ranked_agents) > 0:
        print("\nTop Agent:")
        agent = ranked_agents[0]
        shortlist_marker = "🏆" if agent['isShortlisted'] else "  "
        print(f"{shortlist_marker} #{agent['rank']}: {agent['name']}")
        print(f"   TOPSIS Score: {agent['topsisScore']:.3f}")
        print(f"   Location: {agent['city']}, {agent['country']}")
        if agent['topContributingCriteria']:
            print(f"   Top Criteria: {', '.join(agent['topContributingCriteria'][:2])}")
        if agent['strengths']:
            print(f"   Strengths: {agent['strengths'][0]}")
    else:
        print("⚠️  No agents available to rank")


def test_create_inquiry():
    """Test creating an inquiry"""
    print_section("5. Creating Inquiry")

    inquiry = create_sample_inquiry()

    response = requests.post(f"{BASE_URL}/inquiries", json=inquiry)
    assert response.status_code == 201

    data = response.json()
    print(f"\n✅ Inquiry created: {data['id']}")
    print(f"   Route: {data['shipmentDetails']['origin']} → {data['shipmentDetails']['destination']}")
    print(f"   Status: {data['status']}")

    if len(data['rankedAgents']) > 0:
        shortlisted = [a for a in data['rankedAgents'] if a['isShortlisted']]
        print(f"\n   Shortlisted {len(shortlisted)} agents:")
        for agent in shortlisted[:3]:
            print(f"     #{agent['rank']}: {agent['name']} ({agent['topsisScore']:.3f})")
    else:
        print("   No agents to rank (saved as draft)")

    return data['id']


def test_get_all_inquiries():
    """Test getting all inquiries"""
    print_section("6. Getting All Inquiries")

    response = requests.get(f"{BASE_URL}/inquiries")
    assert response.status_code == 200

    inquiries = response.json()
    print(f"\n✅ Retrieved {len(inquiries)} inquiries")

    for inquiry in inquiries[:3]:
        print(f"\n   {inquiry['shipmentDetails']['origin']} → {inquiry['shipmentDetails']['destination']}")
        print(f"   Mode: {inquiry['shipmentDetails']['mode']}, Status: {inquiry['status']}")
        print(f"   Agents ranked: {len(inquiry['rankedAgents'])}")


def test_get_inquiry_by_id(inquiry_id):
    """Test getting specific inquiry"""
    print_section("7. Getting Inquiry by ID")

    response = requests.get(f"{BASE_URL}/inquiries/{inquiry_id}")
    assert response.status_code == 200

    inquiry = response.json()
    print(f"\n✅ Retrieved inquiry: {inquiry_id}")
    print(f"   Route: {inquiry['shipmentDetails']['origin']} → {inquiry['shipmentDetails']['destination']}")
    print(f"   Total Agents Ranked: {len(inquiry['rankedAgents'])}")

    return inquiry


def test_statistics():
    """Test statistics endpoints"""
    print_section("8. Statistics")

    # Inquiry stats
    response = requests.get(f"{BASE_URL}/inquiries/stats/summary")
    assert response.status_code == 200

    stats = response.json()

    print(f"\n📊 Inquiry Statistics:")
    print(f"   Total Inquiries: {stats['totalInquiries']}")
    print(f"   Completed: {stats['completed']}")
    print(f"   Drafts: {stats['drafts']}")

    if stats['topRoutes']:
        print(f"\n   Top Routes:")
        for route in stats['topRoutes'][:3]:
            print(f"     {route['route']}: {route['count']} inquiries")

    # Agent stats
    response = requests.get(f"{BASE_URL}/agents/stats/summary")
    assert response.status_code == 200

    agent_stats = response.json()
    print(f"\n📊 Agent Statistics:")
    print(f"   Total Agents: {agent_stats['totalAgents']}")
    print(f"   Auto-Learning Enabled: {agent_stats['autoLearningAgents']}")

    if agent_stats['totalAgents'] > 0:
        print(f"   Overall Average Rating: {agent_stats['overallAverageRating']:.2f}/5.0")


def test_error_handling():
    """Test error handling"""
    print_section("9. Error Handling")

    # Get non-existent inquiry
    print("\n🧪 Testing: Get non-existent inquiry")
    response = requests.get(f"{BASE_URL}/inquiries/non-existent-id")
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")

    # Get non-existent agent
    print("\n🧪 Testing: Get non-existent agent")
    response = requests.get(f"{BASE_URL}/agents/non-existent-id")
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")


def test_cleanup(inquiry_id=None, agent_id=None):
    """Clean up test data"""
    print_section("10. Cleanup")

    if inquiry_id:
        response = requests.delete(f"{BASE_URL}/inquiries/{inquiry_id}")
        if response.status_code == 204:
            print(f"✅ Deleted test inquiry: {inquiry_id}")

    if agent_id:
        response = requests.delete(f"{BASE_URL}/agents/{agent_id}")
        if response.status_code == 204:
            print(f"✅ Deleted test agent: {agent_id}")


def run_all_tests():
    """Run complete test suite"""
    print("\n" + "#" * 70)
    print("# CARGO SYSTEM - UNIFIED API TEST SUITE")
    print("# Testing Agent Management + Inquiry Ranking")
    print("#" * 70)

    inquiry_id = None
    agent_id = None

    try:
        test_health_checks()

        # Test no-agents scenario
        draft_inquiry_id = test_no_agents_scenario()

        # Create an agent
        agent_id = test_create_agent()

        # Test with agents
        test_preview_ranking()
        inquiry_id = test_create_inquiry()

        test_get_all_inquiries()
        test_get_inquiry_by_id(inquiry_id)

        test_statistics()
        test_error_handling()

        # Cleanup
        test_cleanup(inquiry_id, agent_id)
        if draft_inquiry_id:
            test_cleanup(inquiry_id=draft_inquiry_id)

        print_section("✅ ALL TESTS PASSED!")
        print("\n🎉 Cargo System API is working correctly!")
        print("\n📖 API Documentation: http://localhost:8000/docs")
        print("💾 Database: cargo_system.db")

    except requests.exceptions.ConnectionError as e:
        print("\n❌ Cannot connect to API!")
        print("   Make sure the API is running:")
        print("   python cargo_system_api.py")
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_all_tests()