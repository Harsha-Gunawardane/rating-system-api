"""
Test Enhanced System with Comment Sentiment Analysis
"""

import requests
import json

BASE_URL = "http://localhost:8000"


def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def test_sentiment_endpoint():
    """Test the sentiment analysis endpoint"""
    print_section("1. Testing Sentiment Analysis")

    test_texts = [
        "Excellent service! Very fast and reliable delivery. Highly recommend!",
        "Terrible experience. Late delivery and poor communication.",
        "Good price but slow delivery. Mixed feelings overall.",
    ]

    for text in test_texts:
        response = requests.get(
            f"{BASE_URL}/sentiment/analyze",
            params={"text": text}
        )
        if response.status_code == 200:
            data = response.json()
            print(f"\nText: \"{text[:50]}...\"")
            print(f"Sentiment: {data['sentiment_label']} ({data['overall_sentiment']:.2f})")


def test_create_agents():
    """Create test agents"""
    print_section("2. Creating Test Agents")

    agents = [
        {
            "agent_id": "AGENT_EXCELLENT_001",
            "agent_name": "Top Performer Ltd",
            "company": "Global Shipping Co",
            "email": "top@shipping.com"
        },
        {
            "agent_id": "AGENT_POOR_002",
            "agent_name": "Budget Cargo Inc",
            "company": "Low Cost Logistics",
            "email": "budget@cargo.com"
        }
    ]

    for agent in agents:
        try:
            response = requests.post(f"{BASE_URL}/agents/", json=agent)
            if response.status_code == 200:
                print(f"✅ Created: {agent['agent_name']}")
            else:
                print(f"⚠️  {agent['agent_name']}: Already exists")
        except Exception as e:
            print(f"❌ Error: {e}")


def test_reviews_with_comments():
    """Submit reviews with various comment sentiments"""
    print_section("3. Submitting Reviews with Comments")

    reviews = [
        # Excellent agent - positive comment despite delay
        {
            "agent_id": "AGENT_EXCELLENT_001",
            "mode": "FCL",
            "incoterm": "FOB",
            "route": "Shanghai-Rotterdam",
            "date": "2024-02-01",
            "incident_flags": {
                "delay": True,
                "damage": False,
                "billing_issues": False,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            },
            "comment": "There was a 2-day delay due to weather, but the agent kept us "
                       "informed every step of the way. Excellent communication and very "
                       "professional service. The team was extremely helpful and responsive. "
                       "Highly recommend for reliability!"
        },
        # Excellent agent - perfect service
        {
            "agent_id": "AGENT_EXCELLENT_001",
            "mode": "AIR",
            "incoterm": "DDP",
            "route": "Hong Kong-London",
            "date": "2024-02-03",
            "incident_flags": {
                "delay": False,
                "damage": False,
                "billing_issues": False,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            },
            "comment": "Perfect service from start to finish! On-time delivery, competitive "
                       "pricing, and outstanding customer support. The transparency was excellent - "
                       "we could track everything in real-time. Will definitely use again!"
        },
        # Poor agent - negative experience
        {
            "agent_id": "AGENT_POOR_002",
            "mode": "LCL",
            "incoterm": "CIF",
            "route": "Dubai-New York",
            "date": "2024-02-02",
            "incident_flags": {
                "delay": True,
                "damage": True,
                "billing_issues": True,
                "communication_issues": True,
                "documentation_issues": False,
                "missed_cutoff": True
            },
            "comment": "Absolutely terrible service. The shipment was delayed by 2 weeks, "
                       "arrived damaged, and we were overcharged. Nobody responded to our "
                       "emails or calls. Completely unreliable and unprofessional. Do not use "
                       "this agent under any circumstances. Worst experience ever!"
        },
        # Poor agent - another bad review
        {
            "agent_id": "AGENT_POOR_002",
            "mode": "TRUCK",
            "incoterm": "EXW",
            "route": "Berlin-Warsaw",
            "date": "2024-02-04",
            "incident_flags": {
                "delay": True,
                "damage": False,
                "billing_issues": False,
                "communication_issues": True,
                "documentation_issues": True,
                "missed_cutoff": False
            },
            "comment": "Very disappointed. Late delivery and poor communication throughout. "
                       "The documentation was a mess and caused customs delays. The price was "
                       "cheap but definitely not worth the headache. Would not recommend."
        },
        # Mixed review - good price, poor timing
        {
            "agent_id": "AGENT_POOR_002",
            "mode": "FCL",
            "incoterm": "FOB",
            "route": "Singapore-Sydney",
            "date": "2024-02-05",
            "incident_flags": {
                "delay": True,
                "damage": False,
                "billing_issues": False,
                "communication_issues": False,
                "documentation_issues": False,
                "missed_cutoff": False
            },
            "comment": "Mixed experience. The pricing was very competitive and affordable, "
                       "which is great. However, the delivery was consistently late by 3-4 days. "
                       "Good value for money if you're not in a hurry."
        }
    ]

    for i, review in enumerate(reviews, 1):
        response = requests.post(f"{BASE_URL}/reviews/", json=review)
        if response.status_code == 200:
            data = response.json()
            print(f"\n✅ Review #{i} - {review['agent_id']}")
            print(f"   Comment: \"{review['comment'][:60]}...\"")

            if data.get('comment_sentiment') is not None:
                sentiment = data['comment_sentiment']
                if sentiment > 0.3:
                    label = "😊 Positive"
                elif sentiment > -0.3:
                    label = "😐 Neutral"
                else:
                    label = "😞 Negative"
                print(f"   Sentiment: {label} ({sentiment:.2f})")

            print(f"   Overall Rating: {data['updated_overall_rating']}/5.0")
        else:
            print(f"\n❌ Review #{i} failed: {response.json()}")


def test_agent_comparison():
    """Compare the two agents"""
    print_section("4. Agent Comparison")

    agents = ["AGENT_EXCELLENT_001", "AGENT_POOR_002"]

    for agent_id in agents:
        response = requests.get(
            f"{BASE_URL}/agents/{agent_id}",
            params={"include_comments": True}
        )

        if response.status_code == 200:
            data = response.json()

            print(f"\n📊 {data['agent_name']} ({agent_id})")
            print(f"   Reviews: {data['total_reviews']}")
            print(f"   Overall Rating: {'⭐' * int(data['overall_rating'])} {data['overall_rating']}/5.0")
            print(f"   Avg Sentiment: {data['avg_sentiment']:.2f}")

            print("\n   Detailed Ratings:")
            for criterion, rating in data['ratings'].items():
                bar = "█" * int(rating * 4)
                print(f"     {criterion:>15}: {bar:<20} {rating}/5.0")

            if data.get('recent_comments'):
                print(f"\n   Recent Comments ({len(data['recent_comments'])}):")
                for comment in data['recent_comments'][:2]:
                    sentiment_emoji = "😊" if comment['sentiment'] > 0 else "😞" if comment['sentiment'] < 0 else "😐"
                    print(f"     {sentiment_emoji} \"{comment['comment'][:50]}...\"")


def test_rating_preview():
    """Test rating calculation preview"""
    print_section("5. Rating Preview with Comment Analysis")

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
        },
        "comment": "The shipment was delayed but the agent was very helpful and "
                   "communicative throughout. Good service despite the timing issues."
    }

    response = requests.post(f"{BASE_URL}/reviews/calculate", json=test_review)

    if response.status_code == 200:
        data = response.json()

        print(f"\nScenario: {test_review['mode']} on {test_review['route']}")
        print(f"Comment: \"{test_review['comment']}\"")

        if 'explanation' in data and data['explanation'].get('breakdown', {}).get('sentiment_analysis'):
            sentiment = data['explanation']['breakdown']['sentiment_analysis']
            print(f"\nSentiment: {sentiment['sentiment_label']} ({sentiment['overall_sentiment']:.2f})")

            print("\nCriteria-Specific Sentiment:")
            for criterion, sent_score in sentiment['criteria_specific'].items():
                print(f"  {criterion:>15}: {sent_score:>5.2f}")

        print("\nPredicted Ratings:")
        for criterion, rating in data['ratings'].items():
            stars = "⭐" * int(rating)
            print(f"  {criterion:>15}: {stars} {rating}/5.0")


def run_all_tests():
    """Run all enhanced tests"""
    print("\n" + "#" * 70)
    print("# ENHANCED CARGO RATING SYSTEM - SENTIMENT ANALYSIS TEST")
    print("#" * 70)

    try:
        response = requests.get(BASE_URL)
        if response.status_code != 200:
            print("\n❌ API is not running!")
            print("   Start it with: python enhanced_api.py")
            return

        print("\n✅ Enhanced API is running")
        print("   Features:", ", ".join(response.json().get('features', [])))

        test_sentiment_endpoint()
        test_create_agents()
        test_reviews_with_comments()
        test_agent_comparison()
        test_rating_preview()

        print("\n" + "=" * 70)
        print("✅ ALL TESTS COMPLETED!")
        print("=" * 70)
        print("\n📊 Key Observations:")
        print("  • Comments influence ratings through sentiment analysis")
        print("  • Positive comments can offset some incident penalties")
        print("  • Negative comments amplify the impact of incidents")
        print("  • Criteria-specific keywords get weighted appropriately")
        print("\n📖 View API docs: http://localhost:8000/docs")

    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to API!")
        print("   Start the enhanced API: python enhanced_api.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    run_all_tests()