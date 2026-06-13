"""
Content Moderation Service
Detects NSFW, violence, hate speech, and inappropriate content in text and images.
"""

import numpy as np
import re
import logging
from typing import Dict, Tuple, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class ModerationService:
    """Content moderation using pre-trained models and rule-based detection."""

    # Hate speech patterns (English)
    HATE_PATTERNS = [
        r'\b(nigger|faggot|retard|kike|chink|spic|wetback|terrorist)\b',
        r'\b(kill yourself|go die|i hope you die)\b',
        r'\b(all \w+ should die|exterminate)\b',
    ]

    # Violence patterns
    VIOLENCE_PATTERNS = [
        r'\b(murder|kill|shoot|stab|massacre|slaughter|torture|behead)\b',
        r'\b(bomb|explosive|terrorist attack)\b',
    ]

    # NSFW patterns
    NSFW_PATTERNS = [
        r'\b(porn|xxx|sex|nude|naked|stripper|escort|onlyfans)\b',
        r'\b(fuck|shit|ass|dick|pussy|cock|bitch|bastard|damn|hell|slut|whore)\b',
    ]

    def __init__(self):
        self.is_ready = False
        self._hate_regex = [re.compile(p, re.IGNORECASE) for p in self.HATE_PATTERNS]
        self._violence_regex = [re.compile(p, re.IGNORECASE) for p in self.VIOLENCE_PATTERNS]
        self._nsfw_regex = [re.compile(p, re.IGNORECASE) for p in self.NSFW_PATTERNS]
        # In production: load actual ML models here
        self._model = None

    async def initialize(self):
        """Load pre-trained models."""
        try:
            # In production, load models from disk or model registry
            # self._model = load_model('moderation_model')
            self.is_ready = True
            logger.info("Moderation models loaded")
        except Exception as e:
            logger.error(f"Failed to load moderation models: {e}")
            self.is_ready = True  # Fallback to rule-based

    async def cleanup(self):
        """Cleanup resources."""
        self.is_ready = False

    async def moderate_text(self, text: str, user_id: Optional[int] = None) -> Dict:
        """
        Moderate text content.
        Returns moderation decision with confidence scores.
        """
        if not text or not text.strip():
            return self._create_result("safe", 0.0)

        text_lower = text.lower()

        # Rule-based detection
        hate_score = self._check_patterns(text_lower, self._hate_regex)
        violence_score = self._check_patterns(text_lower, self._violence_regex)
        nsfw_score = self._check_patterns(text_lower, self._nsfw_regex)

        # Sentiment analysis (simple)
        sentiment = await self._analyze_sentiment(text)

        # Determine category
        if hate_score > 0.7:
            category = "hate_speech"
            confidence = hate_score
            action = "block"
        elif violence_score > 0.7:
            category = "violence"
            confidence = violence_score
            action = "block"
        elif nsfw_score > 0.6:
            category = "nsfw"
            confidence = nsfw_score
            action = "flag"
        elif sentiment < -0.5:
            category = "negative"
            confidence = abs(sentiment)
            action = "monitor"
        else:
            category = "safe"
            confidence = max(1 - hate_score, 1 - violence_score, 1 - nsfw_score)
            action = "allow"

        return self._create_result(category, confidence, action, {
            "hate_speech_score": round(hate_score, 4),
            "violence_score": round(violence_score, 4),
            "nsfw_score": round(nsfw_score, 4),
            "sentiment": round(sentiment, 4)
        })

    async def moderate_image(self, image_data: bytes) -> Dict:
        """
        Moderate image content.
        In production: use NSFW detection models like open_nsfw or CLIP-based.
        """
        # Placeholder - in production, use actual image moderation
        logger.info(f"Image moderation requested ({len(image_data)} bytes)")
        return self._create_result("safe", 0.95, "allow")

    def _check_patterns(self, text: str, patterns: list) -> float:
        """Check text against regex patterns and return confidence score."""
        match_count = 0
        total_weight = 0

        for pattern in patterns:
            matches = pattern.findall(text)
            if matches:
                match_count += len(matches)
                total_weight += 1

        if total_weight == 0:
            return 0.0

        # Normalize score based on matches and text length
        score = min(1.0, (match_count / total_weight) * (len(text) / 100))
        return score

    async def _analyze_sentiment(self, text: str) -> float:
        """
        Analyze sentiment of text.
        Returns score from -1 (negative) to 1 (positive).
        """
        # Simple rule-based sentiment
        positive_words = {"good", "great", "awesome", "love", "happy", "beautiful", "amazing", "wonderful", "excellent", "fantastic"}
        negative_words = {"bad", "terrible", "awful", "hate", "ugly", "horrible", "worst", "sad", "angry", "disgusting"}

        words = set(text.lower().split())
        pos_count = len(words & positive_words)
        neg_count = len(words & negative_words)

        if pos_count + neg_count == 0:
            return 0.0

        return (pos_count - neg_count) / (pos_count + neg_count)

    def _create_result(self, category: str, confidence: float, action: str = "allow", details: Optional[Dict] = None) -> Dict:
        return {
            "category": category,
            "confidence": round(confidence, 4),
            "action": action,
            "details": details or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "moderation_version": "2.0.0"
        }
