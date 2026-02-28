"""
Test Suite for Agent Management API
Run this to verify all CRUD operations work correctly
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"


def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def test_health_check():
    """Test API health check"""
    print_section("1. Health Check")

    response = requests.get(f"{BASE_URL}/")
    assert response.status_code == 200

    data = response.json()
    print(f"✅ API Status: {data['status']}")
    print(f"   Version: {data['version']}")
    print(f"   Message: {data['message']}")


def test_create_agents():
    """Test creating multiple agents"""
    print_section("2. Creating Agents")

    agents = [
        {
            "name": "Global Freight Solutions",
            "country": "USA",
            "city": "New York",
            "ratings": {
                "costCompetitiveness": 4.2,
                "onTimeDelivery": 4.5,
                "reliability": 4.3,
                "transparency": 4.0,
                "serviceQuality": 4.4,
                "flexibilityCommunication": 4.1
            },
            "automationEnabled": True
        },
        {
            "name": "Asia Logistics Express",
            "country": "Singapore",
            "city": "Singapore",
            "ratings": {
                "costCompetitiveness": 4.8,
                "onTimeDelivery": 4.2,
                "reliability": 4.0,
                "transparency": 3.8,
                "serviceQuality": 4.0,
                "flexibilityCommunication": 4.3
            },
            "automationEnabled": False
        },
        {
            "name": "European Cargo Services",
            "country": "Germany",
            "city": "Hamburg",
            "ratings": {
                "costCompetitiveness": 3.5,
                "onTimeDelivery": 4.8,
                "reliability": 4.7,
                "transparency": 4.5,
                "serviceQuality": 4.6,
                "flexibilityCommunication": 4.2
            },
            "automationEnabled": True
        },
        {
            "name": "Budget Shipping Co",
            "country": "India",
            "city": "Mumbai",
            "ratings": {
                "costCompetitiveness": 4.9,
                "onTimeDelivery": 3.2,
                "reliability": 3.5,
                "transparency": 3.0,
                "serviceQuality": 3.4,
                "flexibilityCommunication": 3.8
            },
            "automationEnabled": False
        }
    ]

    created_ids = []

    for agent in agents:
        response = requests.post(f"{BASE_URL}/agents", json=agent)
        assert response.status_code == 201

        data = response.json()
        created_ids.append(data['id'])

        print(f"\n✅ Created: {data['name']}")
        print(f"   ID: {data['id']}")
        print(f"   Location: {data['city']}, {data['country']}")
        print(f"   Automation: {'Enabled' if data['automationEnabled'] else 'Disabled'}")

    return created_ids


def test_get_all_agents():
    """Test getting all agents"""
    print_section("3. Getting All Agents")

    response = requests.get(f"{BASE_URL}/agents")
    assert response.status_code == 200

    agents = response.json()
    print(f"\n✅ Retrieved {len(agents)} agents")

    for agent in agents[:3]:  # Show first 3
        avg_rating = sum(agent['ratings'].values()) / len(agent['ratings'])
        print(f"\n   {agent['name']}")
        print(f"   Rating: {avg_rating:.2f}/5.0")
        print(f"   Location: {agent['city']}, {agent['country']}")

    return agents


def test_get_agent_by_id(agent_id):
    """Test getting specific agent"""
    print_section("4. Getting Agent by ID")

    response = requests.get(f"{BASE_URL}/agents/{agent_id}")
    assert response.status_code == 200

    agent = response.json()
    print(f"\n✅ Retrieved: {agent['name']}")
    print(f"\n   Ratings:")
    for criterion, rating in agent['ratings'].items():
        print(f"     {criterion:30s}: {rating:.1f}/5.0")

    return agent


def test_update_agent(agent_id):
    """Test updating an agent"""
    print_section("5. Updating Agent")

    updates = {
        "name": "Global Freight Solutions (Updated)",
        "ratings": {
            "costCompetitiveness": 4.5,
            "onTimeDelivery": 4.7,
            "reliability": 4.6,
            "transparency": 4.3,
            "serviceQuality": 4.5,
            "flexibilityCommunication": 4.4
        }
    }

    response = requests.put(f"{BASE_URL}/agents/{agent_id}", json=updates)
    assert response.status_code == 200

    updated = response.json()
    print(f"\n✅ Updated: {updated['name']}")
    print(f"   New Average Rating: {sum(updated['ratings'].values()) / len(updated['ratings']):.2f}")


def test_toggle_automation(agent_id):
    """Test toggling automation"""
    print_section("6. Toggling Automation")

    # Enable automation
    response = requests.patch(f"{BASE_URL}/agents/{agent_id}/automation?enabled=true")
    assert response.status_code == 200

    agent = response.json()
    print(f"\n✅ Automation enabled for: {agent['name']}")
    assert agent['automationEnabled'] == True

    # Disable automation
    response = requests.patch(f"{BASE_URL}/agents/{agent_id}/automation?enabled=false")
    assert response.status_code == 200

    agent = response.json()
    print(f"✅ Automation disabled for: {agent['name']}")
    assert agent['automationEnabled'] == False


def test_filtering():
    """Test filtering agents"""
    print_section("7. Testing Filters")

    # Filter by automation
    print("\n📋 Agents with automation enabled:")
    response = requests.get(f"{BASE_URL}/agents?automation_enabled=true")
    assert response.status_code == 200

    agents = response.json()
    for agent in agents:
        print(f"   ✅ {agent['name']}")

    # Filter by country
    print("\n📋 Agents in Germany:")
    response = requests.get(f"{BASE_URL}/agents?country=Germany")
    assert response.status_code == 200

    agents = response.json()
    for agent in agents:
        print(f"   ✅ {agent['name']} - {agent['city']}")


def test_search():
    """Test search functionality"""
    print_section("8. Testing Search")

    search_queries = ["Global", "Singapore", "Cargo"]

    for query in search_queries:
        response = requests.get(f"{BASE_URL}/agents/search/{query}")
        assert response.status_code == 200

        results = response.json()
        print(f"\n🔍 Search '{query}': {len(results)} results")
        for agent in results:
            print(f"   - {agent['name']} ({agent['city']}, {agent['country']})")


def test_statistics():
    """Test statistics endpoint"""
    print_section("9. Statistics Summary")

    response = requests.get(f"{BASE_URL}/agents/stats/summary")
    assert response.status_code == 200

    stats = response.json()

    print(f"\n📊 Total Agents: {stats['totalAgents']}")
    print(f"📊 Auto-Learning: {stats['autoLearningAgents']}")
    print(f"📊 Overall Avg Rating: {stats['overallAverageRating']:.2f}/5.0")

    print("\n🏆 Top Agents:")
    for i, agent in enumerate(stats['topAgents'][:3], 1):
        print(f"   {i}. {agent['name']} - {agent['avgRating']:.2f}/5.0")

    print("\n📈 Average Ratings by Criterion:")
    for criterion, rating in stats['averageRatings'].items():
        print(f"   {criterion:30s}: {rating:.2f}/5.0")


def test_delete_agent(agent_id):
    """Test deleting an agent"""
    print_section("10. Deleting Agent")

    # Get agent name first
    response = requests.get(f"{BASE_URL}/agents/{agent_id}")
    agent_name = response.json()['name']

    # Delete
    response = requests.delete(f"{BASE_URL}/agents/{agent_id}")
    assert response.status_code == 204

    print(f"\n✅ Deleted: {agent_name}")

    # Verify deletion
    response = requests.get(f"{BASE_URL}/agents/{agent_id}")
    assert response.status_code == 404
    print(f"✅ Verified: Agent no longer exists")


def test_error_handling():
    """Test error handling"""
    print_section("11. Error Handling")

    # Get non-existent agent
    print("\n🧪 Testing: Get non-existent agent")
    response = requests.get(f"{BASE_URL}/agents/non-existent-id")
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")

    # Update non-existent agent
    print("\n🧪 Testing: Update non-existent agent")
    response = requests.put(
        f"{BASE_URL}/agents/non-existent-id",
        json={"name": "Test"}
    )
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")

    # Delete non-existent agent
    print("\n🧪 Testing: Delete non-existent agent")
    response = requests.delete(f"{BASE_URL}/agents/non-existent-id")
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")

    # Create agent with invalid ratings
    print("\n🧪 Testing: Invalid rating value")
    response = requests.post(
        f"{BASE_URL}/agents",
        json={
            "name": "Test",
            "country": "Test",
            "city": "Test",
            "ratings": {
                "costCompetitiveness": 6.0,  # Invalid (>5.0)
                "onTimeDelivery": 4.0,
                "reliability": 4.0,
                "transparency": 4.0,
                "serviceQuality": 4.0,
                "flexibilityCommunication": 4.0
            },
            "automationEnabled": False
        }
    )
    assert response.status_code == 422  # Validation error
    print("   ✅ Returns 422 validation error as expected")


def run_all_tests():
    """Run complete test suite"""
    print("\n" + "#" * 70)
    print("# AGENT MANAGEMENT API - COMPREHENSIVE TEST SUITE")
    print("#" * 70)

    try:
        # Check API is running
        test_health_check()

        # CRUD operations
        created_ids = test_create_agents()
        agents = test_get_all_agents()

        if created_ids:
            test_get_agent_by_id(created_ids[0])
            test_update_agent(created_ids[0])
            test_toggle_automation(created_ids[1])

        # Advanced features
        test_filtering()
        test_search()
        test_statistics()

        # Cleanup (delete one agent)
        if created_ids:
            test_delete_agent(created_ids[-1])

        # Error handling
        test_error_handling()

        print_section("✅ ALL TESTS PASSED!")
        print("\n🎉 Agent Management API is working correctly!")
        print("\n📖 API Documentation: http://localhost:8000/docs")
        print("💾 Database: agents.db")

    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to API!")
        print("   Make sure the API is running:")
        print("   python agent_management_api.py")
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")


if __name__ == "__main__":
    run_all_tests()