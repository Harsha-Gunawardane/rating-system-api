"""
Production-Ready Cargo Agent Rating System
Rule-Based Approach (No ML - Honest and Reliable)

This system uses expert-defined rules to calculate ratings based on incidents.
Perfect for when you don't have historical review data.
"""

from typing import Dict, List
from datetime import datetime
import json


class CargoAgentRatingSystem:
    """
    Rule-based rating system for cargo service agents.
    Uses business logic to convert incidents into ratings.
    """

    def __init__(self):
        self.criteria = ['cost', 'reliability', 'on_time', 'service', 'flexibility', 'transparency']

        # Impact weights for each incident type on each criterion
        self.impact_matrix = {
            'delay': {
                'on_time': -1.5,  # Severe impact
                'reliability': -0.8,
                'service': -0.5,
                'flexibility': 0.2,  # Might show they tried to solve it
                'transparency': -0.3,
                'cost': 0.0
            },
            'damage': {
                'reliability': -1.2,
                'service': -1.0,
                'cost': -0.5,  # Usually costs more
                'on_time': -0.3,
                'transparency': -0.4,
                'flexibility': 0.0
            },
            'billing_issues': {
                'cost': -1.0,
                'transparency': -1.2,
                'service': -0.6,
                'reliability': -0.4,
                'on_time': 0.0,
                'flexibility': 0.0
            },
            'communication_issues': {
                'service': -1.3,
                'transparency': -1.5,
                'reliability': -0.5,
                'flexibility': -0.3,
                'on_time': 0.0,
                'cost': 0.0
            },
            'documentation_issues': {
                'transparency': -1.0,
                'service': -0.7,
                'reliability': -0.5,
                'on_time': -0.4,
                'cost': -0.2,
                'flexibility': 0.0
            },
            'missed_cutoff': {
                'on_time': -1.8,  # Extremely severe
                'reliability': -1.0,
                'service': -0.8,
                'flexibility': -0.5,
                'transparency': -0.3,
                'cost': 0.0
            }
        }

        # Base ratings (starting point for perfect service)
        self.base_ratings = {
            'cost': 4.0,
            'reliability': 4.5,
            'on_time': 4.5,
            'service': 4.0,
            'flexibility': 3.5,
            'transparency': 4.0
        }

        # Modifier for shipment mode (some modes are inherently riskier)
        self.mode_modifiers = {
            'FCL': {'reliability': 0.2, 'cost': 0.1},
            'LCL': {'flexibility': 0.3, 'cost': -0.2},
            'AIR': {'on_time': 0.3, 'cost': -0.5},
            'TRUCK': {'flexibility': 0.4},
            'RAIL': {'cost': 0.3, 'on_time': -0.2}
        }

        # Incoterm modifiers (different terms = different responsibilities)
        self.incoterm_modifiers = {
            'DDP': {'service': 0.3, 'transparency': 0.2},
            'FOB': {'cost': 0.2},
            'CIF': {'service': 0.1},
            'EXW': {'cost': 0.3, 'service': -0.2},
            'DAP': {'service': 0.2}
        }

    def calculate_ratings(self, review: Dict) -> Dict[str, float]:
        """
        Calculate ratings based on review data

        Args:
            review: Dictionary with keys:
                - mode: str (FCL, LCL, AIR, TRUCK, RAIL)
                - incoterm: str (FOB, CIF, DDP, etc.)
                - route: str (origin-destination)
                - date: str (ISO format)
                - incident_flags: dict of boolean flags

        Returns:
            Dictionary of ratings for each criterion (1.0 to 5.0)
        """
        # Start with base ratings
        ratings = self.base_ratings.copy()

        # Apply mode modifiers
        mode = review.get('mode', 'TRUCK')
        if mode in self.mode_modifiers:
            for criterion, modifier in self.mode_modifiers[mode].items():
                ratings[criterion] += modifier

        # Apply incoterm modifiers
        incoterm = review.get('incoterm', 'FOB')
        if incoterm in self.incoterm_modifiers:
            for criterion, modifier in self.incoterm_modifiers[incoterm].items():
                ratings[criterion] += modifier

        # Apply incident impacts
        incident_flags = review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred and incident_type in self.impact_matrix:
                for criterion, impact in self.impact_matrix[incident_type].items():
                    ratings[criterion] += impact

        # Multiple incidents compound the problem (extra penalty)
        total_incidents = sum(1 for flag in incident_flags.values() if flag)
        if total_incidents >= 3:
            # Severe service breakdown
            for criterion in ['service', 'reliability', 'transparency']:
                ratings[criterion] -= 0.5

        # Clip ratings to valid range [1.0, 5.0]
        for criterion in ratings:
            ratings[criterion] = round(max(1.0, min(5.0, ratings[criterion])), 1)

        return ratings

    def update_agent_ratings(self, agent_id: str, new_review: Dict,
                             current_stats: Dict = None) -> Dict:
        """
        Update aggregate ratings for an agent

        Args:
            agent_id: Unique identifier for the agent
            new_review: New review data
            current_stats: Current aggregate statistics (if any)

        Returns:
            Updated statistics including average ratings
        """
        # Calculate ratings for this review
        review_ratings = self.calculate_ratings(new_review)

        # Initialize if first review
        if current_stats is None:
            current_stats = {
                'agent_id': agent_id,
                'total_reviews': 0,
                'ratings': {c: 0.0 for c in self.criteria},
                'incident_counts': {}
            }

        # Update review count
        current_stats['total_reviews'] += 1
        n = current_stats['total_reviews']

        # Update running average for each criterion
        for criterion in self.criteria:
            old_avg = current_stats['ratings'][criterion]
            new_rating = review_ratings[criterion]
            # Incremental average formula: new_avg = old_avg + (new_value - old_avg) / n
            current_stats['ratings'][criterion] = round(
                old_avg + (new_rating - old_avg) / n, 2
            )

        # Track incident counts
        incident_flags = new_review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred:
                current_stats['incident_counts'][incident_type] = \
                    current_stats['incident_counts'].get(incident_type, 0) + 1

        # Calculate overall rating (weighted average)
        weights = {
            'reliability': 0.25,
            'on_time': 0.25,
            'service': 0.20,
            'cost': 0.15,
            'transparency': 0.10,
            'flexibility': 0.05
        }
        overall = sum(
            current_stats['ratings'][c] * weights[c]
            for c in self.criteria
        )
        current_stats['overall_rating'] = round(overall, 2)

        return current_stats

    def get_rating_explanation(self, review: Dict) -> Dict:
        """
        Get detailed explanation of how ratings were calculated
        """
        ratings = self.calculate_ratings(review)

        explanation = {
            'ratings': ratings,
            'factors': {
                'base': self.base_ratings.copy(),
                'mode_impact': {},
                'incoterm_impact': {},
                'incidents': {}
            }
        }

        # Mode impact
        mode = review.get('mode', 'TRUCK')
        if mode in self.mode_modifiers:
            explanation['factors']['mode_impact'] = self.mode_modifiers[mode]

        # Incoterm impact
        incoterm = review.get('incoterm', 'FOB')
        if incoterm in self.incoterm_modifiers:
            explanation['factors']['incoterm_impact'] = self.incoterm_modifiers[incoterm]

        # Incidents
        incident_flags = review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred and incident_type in self.impact_matrix:
                explanation['factors']['incidents'][incident_type] = \
                    self.impact_matrix[incident_type]

        return explanation


# Example usage and testing
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("CARGO AGENT RATING SYSTEM - DEMO")
    print("=" * 60)

    system = CargoAgentRatingSystem()

    # Test case 1: Perfect shipment
    print("\n📦 Test 1: Perfect Shipment (No incidents)")
    perfect_review = {
        'mode': 'FCL',
        'incoterm': 'FOB',
        'route': 'Shanghai-Rotterdam',
        'date': '2024-01-15',
        'incident_flags': {
            'delay': False,
            'damage': False,
            'billing_issues': False,
            'communication_issues': False,
            'documentation_issues': False,
            'missed_cutoff': False
        }
    }
    ratings = system.calculate_ratings(perfect_review)
    print("\nRatings:")
    for criterion, rating in ratings.items():
        print(f"  {criterion:>15}: {'⭐' * int(rating)} {rating}/5.0")

    # Test case 2: Problematic shipment
    print("\n" + "-" * 60)
    print("\n📦 Test 2: Problematic Shipment (Multiple issues)")
    problem_review = {
        'mode': 'LCL',
        'incoterm': 'CIF',
        'route': 'Hamburg-New York',
        'date': '2024-01-20',
        'incident_flags': {
            'delay': True,
            'damage': True,
            'billing_issues': False,
            'communication_issues': True,
            'documentation_issues': False,
            'missed_cutoff': False
        }
    }
    ratings = system.calculate_ratings(problem_review)
    print("\nRatings:")
    for criterion, rating in ratings.items():
        stars = '⭐' * int(rating) if rating >= 2 else '💔'
        print(f"  {criterion:>15}: {stars} {rating}/5.0")

    # Test case 3: Update agent statistics
    print("\n" + "-" * 60)
    print("\n📊 Test 3: Agent Rating Updates")

    agent_stats = None
    reviews = [perfect_review, problem_review]

    for i, review in enumerate(reviews, 1):
        agent_stats = system.update_agent_ratings('AGENT_001', review, agent_stats)
        print(f"\nAfter Review #{i}:")
        print(f"  Overall Rating: {agent_stats['overall_rating']}/5.0")
        print(f"  Total Reviews: {agent_stats['total_reviews']}")

    print("\n  Final Ratings:")
    for criterion, rating in agent_stats['ratings'].items():
        print(f"    {criterion:>15}: {rating}/5.0")

    print("\n✅ Demo complete!")