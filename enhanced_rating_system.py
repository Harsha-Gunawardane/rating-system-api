"""
Enhanced Cargo Agent Rating System with Sentiment Analysis
Combines rule-based scoring with NLP analysis of user comments
"""

from typing import Dict, List, Optional
from textblob import TextBlob
import re


class EnhancedCargoRatingSystem:
    """
    Rating system that combines:
    1. Rule-based incident scoring
    2. Sentiment analysis from user comments
    3. Keyword extraction for criteria-specific adjustments
    """

    def __init__(self):
        self.criteria = ['cost', 'reliability', 'on_time', 'service', 'flexibility', 'transparency']

        # Impact weights for each incident type
        self.impact_matrix = {
            'delay': {
                'on_time': -1.5,
                'reliability': -0.8,
                'service': -0.5,
                'flexibility': 0.2,
                'transparency': -0.3,
                'cost': 0.0
            },
            'damage': {
                'reliability': -1.2,
                'service': -1.0,
                'cost': -0.5,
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
                'on_time': -1.8,
                'reliability': -1.0,
                'service': -0.8,
                'flexibility': -0.5,
                'transparency': -0.3,
                'cost': 0.0
            }
        }

        # Base ratings
        self.base_ratings = {
            'cost': 4.0,
            'reliability': 4.5,
            'on_time': 4.5,
            'service': 4.0,
            'flexibility': 3.5,
            'transparency': 4.0
        }

        # Keywords that indicate specific criteria in comments
        self.keyword_criteria_map = {
            'cost': [
                'expensive', 'cheap', 'affordable', 'price', 'pricing', 'cost', 'costly',
                'budget', 'overpriced', 'value', 'worth', 'fee', 'charge', 'rate',
                'reasonable price', 'good price', 'fair price', 'high price'
            ],
            'reliability': [
                'reliable', 'trust', 'consistent', 'dependable', 'unreliable', 'inconsistent',
                'always', 'never', 'every time', 'count on', 'rely', 'unpredictable',
                'stable', 'unstable', 'professional', 'unprofessional'
            ],
            'on_time': [
                'late', 'delayed', 'on time', 'punctual', 'early', 'timely', 'prompt',
                'schedule', 'deadline', 'waiting', 'fast', 'slow', 'quick',
                'arrival', 'delivery time', 'eta', 'overdue'
            ],
            'service': [
                'service', 'customer service', 'support', 'helpful', 'responsive',
                'friendly', 'rude', 'polite', 'attitude', 'care', 'attention',
                'professional', 'courteous', 'assistance', 'help'
            ],
            'flexibility': [
                'flexible', 'accommodating', 'rigid', 'inflexible', 'adapt', 'adjust',
                'last minute', 'change', 'emergency', 'urgent', 'willing',
                'cooperative', 'understanding', 'difficult'
            ],
            'transparency': [
                'transparent', 'clear', 'communication', 'update', 'inform', 'notify',
                'tracking', 'visibility', 'hidden', 'unclear', 'confusing',
                'honest', 'dishonest', 'upfront', 'surprise', 'unexpected'
            ]
        }

        # Positive/negative phrases for sentiment boosting
        self.strong_positive = [
            'excellent', 'outstanding', 'amazing', 'fantastic', 'perfect',
            'best', 'superb', 'wonderful', 'exceptional', 'highly recommend',
            'very satisfied', 'extremely happy', 'great experience'
        ]

        self.strong_negative = [
            'terrible', 'worst', 'horrible', 'awful', 'disaster',
            'nightmare', 'never again', 'do not recommend', 'avoid',
            'extremely disappointed', 'very poor', 'unacceptable'
        ]

    def analyze_comment_sentiment(self, comment: str) -> Dict:
        """
        Analyze sentiment of the comment
        Returns: {
            'overall_sentiment': float (-1 to 1),
            'subjectivity': float (0 to 1),
            'criteria_sentiment': dict of criteria-specific sentiments
        }
        """
        if not comment or len(comment.strip()) < 3:
            return {
                'overall_sentiment': 0.0,
                'subjectivity': 0.0,
                'criteria_sentiment': {c: 0.0 for c in self.criteria}
            }

        comment_lower = comment.lower()

        # Overall sentiment using TextBlob
        blob = TextBlob(comment)
        overall_sentiment = blob.sentiment.polarity  # -1 to 1
        subjectivity = blob.sentiment.subjectivity  # 0 to 1

        # Boost for strong positive/negative phrases
        for phrase in self.strong_positive:
            if phrase in comment_lower:
                overall_sentiment = min(1.0, overall_sentiment + 0.3)

        for phrase in self.strong_negative:
            if phrase in comment_lower:
                overall_sentiment = max(-1.0, overall_sentiment - 0.3)

        # Criteria-specific sentiment
        criteria_sentiment = {}

        for criterion in self.criteria:
            # Find sentences mentioning this criterion
            criterion_sentences = []
            keywords = self.keyword_criteria_map[criterion]

            for sentence in blob.sentences:
                sentence_lower = str(sentence).lower()
                if any(keyword in sentence_lower for keyword in keywords):
                    criterion_sentences.append(sentence)

            if criterion_sentences:
                # Average sentiment of relevant sentences
                sentiments = [s.sentiment.polarity for s in criterion_sentences]
                criteria_sentiment[criterion] = sum(sentiments) / len(sentiments)
            else:
                # Use overall sentiment but dampened
                criteria_sentiment[criterion] = overall_sentiment * 0.3

        return {
            'overall_sentiment': overall_sentiment,
            'subjectivity': subjectivity,
            'criteria_sentiment': criteria_sentiment
        }

    def calculate_ratings(self, review: Dict) -> Dict[str, float]:
        """
        Calculate ratings combining incidents and comment sentiment

        Args:
            review: Dictionary with:
                - mode, incoterm, route, date
                - incident_flags: dict of boolean flags
                - comment: str (optional user comment)

        Returns:
            Dictionary of ratings for each criterion
        """
        # Start with base ratings
        ratings = self.base_ratings.copy()

        # Apply incident impacts
        incident_flags = review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred and incident_type in self.impact_matrix:
                for criterion, impact in self.impact_matrix[incident_type].items():
                    ratings[criterion] += impact

        # Multiple incidents compound
        total_incidents = sum(1 for flag in incident_flags.values() if flag)
        if total_incidents >= 3:
            for criterion in ['service', 'reliability', 'transparency']:
                ratings[criterion] -= 0.5

        # Analyze comment if provided
        comment = review.get('comment', '')
        if comment and len(comment.strip()) > 0:
            sentiment_analysis = self.analyze_comment_sentiment(comment)

            # Apply sentiment adjustments
            overall_sentiment = sentiment_analysis['overall_sentiment']
            criteria_sentiment = sentiment_analysis['criteria_sentiment']

            for criterion in self.criteria:
                # Criteria-specific sentiment has more weight
                criterion_sentiment = criteria_sentiment[criterion]

                # Convert sentiment (-1 to 1) to rating adjustment (-1 to +1)
                # Strong positive sentiment can boost rating
                # Strong negative sentiment can lower it further
                sentiment_adjustment = criterion_sentiment * 0.8

                # Apply with weight based on subjectivity
                # (more subjective = more weight on sentiment)
                subjectivity = sentiment_analysis['subjectivity']
                weight = 0.5 + (subjectivity * 0.3)  # 0.5 to 0.8

                ratings[criterion] += sentiment_adjustment * weight

        # Clip to valid range
        for criterion in ratings:
            ratings[criterion] = round(max(1.0, min(5.0, ratings[criterion])), 1)

        return ratings

    def get_rating_explanation(self, review: Dict) -> Dict:
        """
        Get detailed explanation of rating calculation
        """
        ratings = self.calculate_ratings(review)

        explanation = {
            'final_ratings': ratings,
            'breakdown': {
                'base_ratings': self.base_ratings.copy(),
                'incident_impacts': {},
                'sentiment_analysis': None,
                'final_adjustments': {}
            }
        }

        # Incident impacts
        incident_flags = review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred and incident_type in self.impact_matrix:
                explanation['breakdown']['incident_impacts'][incident_type] = \
                    self.impact_matrix[incident_type]

        # Sentiment analysis
        comment = review.get('comment', '')
        if comment:
            sentiment = self.analyze_comment_sentiment(comment)
            explanation['breakdown']['sentiment_analysis'] = {
                'overall_sentiment': sentiment['overall_sentiment'],
                'sentiment_label': self._get_sentiment_label(sentiment['overall_sentiment']),
                'criteria_specific': sentiment['criteria_sentiment'],
                'key_phrases': self._extract_key_phrases(comment)
            }

        return explanation

    def _get_sentiment_label(self, sentiment: float) -> str:
        """Convert sentiment score to label"""
        if sentiment > 0.5:
            return "Very Positive"
        elif sentiment > 0.1:
            return "Positive"
        elif sentiment > -0.1:
            return "Neutral"
        elif sentiment > -0.5:
            return "Negative"
        else:
            return "Very Negative"

    def _extract_key_phrases(self, comment: str) -> Dict[str, List[str]]:
        """Extract key phrases for each criterion"""
        comment_lower = comment.lower()
        key_phrases = {}

        for criterion, keywords in self.keyword_criteria_map.items():
            found = []
            for keyword in keywords:
                if keyword in comment_lower:
                    # Extract sentence containing keyword
                    sentences = comment.split('.')
                    for sentence in sentences:
                        if keyword in sentence.lower():
                            found.append(sentence.strip())
                            break
            if found:
                key_phrases[criterion] = found[:2]  # Max 2 phrases per criterion

        return key_phrases

    def update_agent_ratings(self, agent_id: str, new_review: Dict,
                             current_stats: Dict = None) -> Dict:
        """
        Update aggregate ratings for an agent
        """
        review_ratings = self.calculate_ratings(new_review)

        if current_stats is None:
            current_stats = {
                'agent_id': agent_id,
                'total_reviews': 0,
                'ratings': {c: 0.0 for c in self.criteria},
                'incident_counts': {},
                'recent_comments': []
            }

        # Update review count
        current_stats['total_reviews'] += 1
        n = current_stats['total_reviews']

        # Update running average
        for criterion in self.criteria:
            old_avg = current_stats['ratings'][criterion]
            new_rating = review_ratings[criterion]
            current_stats['ratings'][criterion] = round(
                old_avg + (new_rating - old_avg) / n, 2
            )

        # Track incidents
        incident_flags = new_review.get('incident_flags', {})
        for incident_type, occurred in incident_flags.items():
            if occurred:
                current_stats['incident_counts'][incident_type] = \
                    current_stats['incident_counts'].get(incident_type, 0) + 1

        # Store recent comments (last 10)
        comment = new_review.get('comment', '')
        if comment:
            current_stats['recent_comments'].insert(0, {
                'comment': comment,
                'date': new_review.get('date', ''),
                'sentiment': self.analyze_comment_sentiment(comment)['overall_sentiment']
            })
            current_stats['recent_comments'] = current_stats['recent_comments'][:10]

        # Calculate overall rating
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


# Demo and testing
if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("ENHANCED CARGO RATING SYSTEM - WITH SENTIMENT ANALYSIS")
    print("=" * 70)

    system = EnhancedCargoRatingSystem()

    # Test 1: Review with positive comment
    print("\n📦 Test 1: Positive Experience Despite Minor Delay")
    print("-" * 70)

    review1 = {
        'mode': 'FCL',
        'incoterm': 'FOB',
        'route': 'Shanghai-Rotterdam',
        'date': '2024-02-05',
        'incident_flags': {
            'delay': True,
            'damage': False,
            'billing_issues': False,
            'communication_issues': False,
            'documentation_issues': False,
            'missed_cutoff': False
        },
        'comment': 'The shipment was delayed by 2 days, but the agent was extremely '
                   'helpful and kept us informed throughout. Great communication and '
                   'very professional service. The price was reasonable too.'
    }

    ratings1 = system.calculate_ratings(review1)
    explanation1 = system.get_rating_explanation(review1)

    print(f"\nComment: \"{review1['comment'][:100]}...\"")
    print(f"\nSentiment: {explanation1['breakdown']['sentiment_analysis']['sentiment_label']}")
    print(f"Overall Sentiment Score: {explanation1['breakdown']['sentiment_analysis']['overall_sentiment']:.2f}")

    print("\nRatings:")
    for criterion, rating in ratings1.items():
        stars = "⭐" * int(rating)
        print(f"  {criterion:>15}: {stars} {rating}/5.0")

    # Test 2: Review with negative comment
    print("\n" + "=" * 70)
    print("\n📦 Test 2: Negative Experience with Multiple Issues")
    print("-" * 70)

    review2 = {
        'mode': 'LCL',
        'incoterm': 'CIF',
        'route': 'Hamburg-New York',
        'date': '2024-02-05',
        'incident_flags': {
            'delay': True,
            'damage': True,
            'billing_issues': False,
            'communication_issues': True,
            'documentation_issues': False,
            'missed_cutoff': False
        },
        'comment': 'Terrible experience. The shipment was late and damaged. Nobody responded '
                   'to our calls or emails. Very unprofessional and unreliable. Would not '
                   'recommend this agent to anyone. Complete disaster.'
    }

    ratings2 = system.calculate_ratings(review2)
    explanation2 = system.get_rating_explanation(review2)

    print(f"\nComment: \"{review2['comment'][:100]}...\"")
    print(f"\nSentiment: {explanation2['breakdown']['sentiment_analysis']['sentiment_label']}")
    print(f"Overall Sentiment Score: {explanation2['breakdown']['sentiment_analysis']['overall_sentiment']:.2f}")

    print("\nRatings:")
    for criterion, rating in ratings2.items():
        stars = "⭐" * int(rating) if rating >= 2 else "💔"
        print(f"  {criterion:>15}: {stars} {rating}/5.0")

    # Test 3: Mixed review
    print("\n" + "=" * 70)
    print("\n📦 Test 3: Mixed Experience - Good Cost, Poor Timeliness")
    print("-" * 70)

    review3 = {
        'mode': 'TRUCK',
        'incoterm': 'DAP',
        'route': 'Berlin-Warsaw',
        'date': '2024-02-05',
        'incident_flags': {
            'delay': True,
            'damage': False,
            'billing_issues': False,
            'communication_issues': True,
            'documentation_issues': False,
            'missed_cutoff': False
        },
        'comment': 'The pricing was very competitive and affordable. However, delivery was '
                   'consistently late and communication was poor. They did not keep us updated '
                   'on the delays. Good value for money though.'
    }

    ratings3 = system.calculate_ratings(review3)
    explanation3 = system.get_rating_explanation(review3)

    print(f"\nComment: \"{review3['comment']}\"")
    print(f"\nSentiment: {explanation3['breakdown']['sentiment_analysis']['sentiment_label']}")

    print("\nCriteria-Specific Sentiment:")
    for criterion, sentiment in explanation3['breakdown']['sentiment_analysis']['criteria_specific'].items():
        label = system._get_sentiment_label(sentiment)
        print(f"  {criterion:>15}: {sentiment:>5.2f} ({label})")

    print("\nFinal Ratings:")
    for criterion, rating in ratings3.items():
        stars = "⭐" * int(rating)
        print(f"  {criterion:>15}: {stars} {rating}/5.0")

    print("\n" + "=" * 70)
    print("✅ Sentiment Analysis Integration Complete!")
    print("=" * 70)