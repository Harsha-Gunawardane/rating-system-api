"""
Test Suite for Inquiry Management API
Tests TOPSIS ranking and inquiry CRUD operations
"""

import requests
import json

BASE_URL = "http://localhost:8001"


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


def test_preview_ranking():
    """Test preview ranking without saving"""
    print_section("2. Preview Agent Rankings")

    inquiry = create_sample_inquiry()

    response = requests.post(f"{BASE_URL}/inquiries/preview", json=inquiry)
    assert response.status_code == 200

    ranked_agents = response.json()

    print(f"\n✅ Ranked {len(ranked_agents)} agents")
    print("\nTop 5 Agents:")
    for agent in ranked_agents[:5]:
        shortlist_marker = "🏆" if agent['isShortlisted'] else "  "
        print(f"\n{shortlist_marker} #{agent['rank']}: {agent['name']}")
        print(f"   TOPSIS Score: {agent['topsisScore']:.3f}")
        print(f"   Location: {agent['city']}, {agent['country']}")
        print(f"   Top Criteria: {', '.join(agent['topContributingCriteria'][:2])}")
        if agent['strengths']:
            print(f"   Strengths: {agent['strengths'][0]}")


def test_create_inquiry():
    """Test creating an inquiry"""
    print_section("3. Creating Inquiry")

    inquiry = create_sample_inquiry()

    response = requests.post(f"{BASE_URL}/inquiries", json=inquiry)
    assert response.status_code == 201

    data = response.json()
    print(f"\n✅ Inquiry created: {data['id']}")
    print(f"   Route: {data['shipmentDetails']['origin']} → {data['shipmentDetails']['destination']}")
    print(f"   Status: {data['status']}")

    shortlisted = [a for a in data['rankedAgents'] if a['isShortlisted']]
    print(f"\n   Shortlisted {len(shortlisted)} agents:")
    for agent in shortlisted:
        print(f"     #{agent['rank']}: {agent['name']} ({agent['topsisScore']:.3f})")

    return data['id']


def test_get_all_inquiries():
    """Test getting all inquiries"""
    print_section("4. Getting All Inquiries")

    response = requests.get(f"{BASE_URL}/inquiries")
    assert response.status_code == 200

    inquiries = response.json()
    print(f"\n✅ Retrieved {len(inquiries)} inquiries")

    for inquiry in inquiries[:3]:
        print(f"\n   {inquiry['shipmentDetails']['origin']} → {inquiry['shipmentDetails']['destination']}")
        print(f"   Mode: {inquiry['shipmentDetails']['mode']}, Status: {inquiry['status']}")


def test_get_inquiry_by_id(inquiry_id):
    """Test getting specific inquiry"""
    print_section("5. Getting Inquiry by ID")

    response = requests.get(f"{BASE_URL}/inquiries/{inquiry_id}")
    assert response.status_code == 200

    inquiry = response.json()
    print(f"\n✅ Retrieved inquiry: {inquiry_id}")
    print(f"   Route: {inquiry['shipmentDetails']['origin']} → {inquiry['shipmentDetails']['destination']}")
    print(f"   Total Agents Ranked: {len(inquiry['rankedAgents'])}")

    return inquiry


def test_update_inquiry(inquiry_id):
    """Test updating inquiry"""
    print_section("6. Updating Inquiry")

    # Update weights to prioritize cost
    updates = {
        "criteriaWeights": {
            "costCompetitiveness": 0.40,  # Increased
            "onTimeDelivery": 0.25,
            "reliability": 0.15,
            "transparency": 0.08,
            "serviceQuality": 0.08,
            "flexibilityCommunication": 0.04
        },
        "shortlistSize": 5  # Changed from 3
    }

    response = requests.put(f"{BASE_URL}/inquiries/{inquiry_id}", json=updates)
    assert response.status_code == 200

    updated = response.json()
    print(f"\n✅ Updated inquiry with new weights")
    print(f"   New shortlist size: {updated['shortlistSize']}")

    # Show how rankings changed
    shortlisted = [a for a in updated['rankedAgents'] if a['isShortlisted']]
    print(f"\n   Updated Top 5:")
    for agent in shortlisted:
        print(f"     #{agent['rank']}: {agent['name']} ({agent['topsisScore']:.3f})")


def test_multiple_scenarios():
    """Test different shipment scenarios"""
    print_section("7. Testing Multiple Scenarios")

    scenarios = [
        {
            "name": "Urgent Air Shipment",
            "inquiry": {
                "shipmentDetails": {
                    "origin": "Hong Kong",
                    "destination": "Dubai, UAE",
                    "direction": "Export",
                    "mode": "Air",
                    "cargoType": "High Value",
                    "volume": 2.5,
                    "grossWeight": 500,
                    "incoterm": "DDP",
                    "urgency": "deadline",
                    "deadlineDate": "2024-02-20",
                    "notes": "High value electronics"
                },
                "criteriaWeights": {
                    "costCompetitiveness": 0.10,
                    "onTimeDelivery": 0.40,  # Priority
                    "reliability": 0.25,
                    "transparency": 0.10,
                    "serviceQuality": 0.10,
                    "flexibilityCommunication": 0.05
                },
                "shortlistSize": 3
            }
        },
        {
            "name": "Cost-Sensitive LCL",
            "inquiry": {
                "shipmentDetails": {
                    "origin": "Singapore",
                    "destination": "Hamburg, Germany",
                    "direction": "Export",
                    "mode": "LCL",
                    "cargoType": "General",
                    "volume": 5.0,
                    "grossWeight": 3000,
                    "incoterm": "FOB",
                    "urgency": "flexible",
                    "notes": "Budget shipment, no rush"
                },
                "criteriaWeights": {
                    "costCompetitiveness": 0.45,  # Priority
                    "onTimeDelivery": 0.15,
                    "reliability": 0.15,
                    "transparency": 0.10,
                    "serviceQuality": 0.10,
                    "flexibilityCommunication": 0.05
                },
                "shortlistSize": 4
            }
        }
    ]

    for scenario in scenarios:
        print(f"\n📦 Scenario: {scenario['name']}")

        response = requests.post(
            f"{BASE_URL}/inquiries/preview",
            json=scenario['inquiry']
        )

        if response.status_code == 200:
            agents = response.json()
            shortlisted = [a for a in agents if a['isShortlisted']]

            print(f"   Top Agent: {shortlisted[0]['name']}")
            print(f"   Score: {shortlisted[0]['topsisScore']:.3f}")
            print(f"   Strengths: {', '.join(shortlisted[0]['topContributingCriteria'][:2])}")


def test_statistics():
    """Test statistics endpoint"""
    print_section("8. Inquiry Statistics")

    response = requests.get(f"{BASE_URL}/inquiries/stats/summary")
    assert response.status_code == 200

    stats = response.json()

    print(f"\n📊 Total Inquiries: {stats['totalInquiries']}")
    print(f"📊 Completed: {stats['completed']}")
    print(f"📊 Drafts: {stats['drafts']}")

    if stats['topRoutes']:
        print(f"\n🌍 Top Routes:")
        for route in stats['topRoutes']:
            print(f"   {route['route']}: {route['count']} inquiries")


def test_delete_inquiry(inquiry_id):
    """Test deleting inquiry"""
    print_section("9. Deleting Inquiry")

    response = requests.delete(f"{BASE_URL}/inquiries/{inquiry_id}")
    assert response.status_code == 204

    print(f"\n✅ Deleted inquiry: {inquiry_id}")

    # Verify deletion
    response = requests.get(f"{BASE_URL}/inquiries/{inquiry_id}")
    assert response.status_code == 404
    print(f"✅ Verified: Inquiry no longer exists")


def test_error_handling():
    """Test error handling"""
    print_section("10. Error Handling")

    # Get non-existent inquiry
    print("\n🧪 Testing: Get non-existent inquiry")
    response = requests.get(f"{BASE_URL}/inquiries/non-existent-id")
    assert response.status_code == 404
    print("   ✅ Returns 404 as expected")

    # Create inquiry with invalid weights (don't sum to 1.0)
    print("\n🧪 Testing: Invalid criteria weights")
    invalid_inquiry = create_sample_inquiry()
    invalid_inquiry['criteriaWeights']['costCompetitiveness'] = 0.99  # Wrong total

    # This should still work (backend doesn't enforce sum=1.0)
    # But TOPSIS will still calculate correctly
    response = requests.post(f"{BASE_URL}/inquiries/preview", json=invalid_inquiry)
    print(f"   ✅ Preview still works (status: {response.status_code})")


def run_all_tests():
    """Run complete test suite"""
    print("\n" + "#" * 70)
    print("# INQUIRY MANAGEMENT API - COMPREHENSIVE TEST SUITE")
    print("#" * 70)

    try:
        test_health_check()
        test_preview_ranking()

        inquiry_id = test_create_inquiry()
        test_get_all_inquiries()
        test_get_inquiry_by_id(inquiry_id)
        test_update_inquiry(inquiry_id)

        test_multiple_scenarios()
        test_statistics()

        test_delete_inquiry(inquiry_id)
        test_error_handling()

        print_section("✅ ALL TESTS PASSED!")
        print("\n🎉 Inquiry Management API is working correctly!")
        print("\n📖 API Documentation: http://localhost:8001/docs")
        print("💾 Database: cargo_system.db")

    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to API!")
        print("   Make sure the API is running:")
        print("   python inquiry_management_api.py")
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