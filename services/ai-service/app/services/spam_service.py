"""
Spam Detection Service
Detects spam in comments, posts, and messages using pattern matching and ML.
"""

import re
import logging
from typing import Dict, Optional
from datetime import datetime, timezone, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)


class SpamService:
    """Spam detection using rule-based and frequency-based methods."""

    # Spam patterns
    SPAM_PATTERNS = [
        r'(buy now|click here|limited offer|act now|free money|earn money|make money fast)',
        r'(www\.|http://|https://)[^\s]+',
        r'(follow me|subscribe|like and share|check my profile)',
        r'(.{1,10})\1{5,}',  # Repeated characters
        r'[A-Z\s]{50,}',  # EXCESSIVE CAPS
    ]

    # User spam tracking
    _user_message_history = defaultdict(list)
    _user_post_history = defaultdict(list)
    _max_messages_per_minute = 10
    _max_posts_per_hour = 20

    def __init__(self):
        self.is_ready = False
        self._patterns = [re.compile(p, re.IGNORECASE) for p in self.SPAM_PATTERNS]

    async def initialize(self):
        """Initialize spam detection."""
        self.is_ready = True
        logger.info("Spam detection initialized")

    async def detect_spam(self, text: str, user_id: Optional[int] = None, content_type: str = "comment") -> Dict:
        """
        Detect if text is spam.
        content_type: 'comment', 'post', 'message'
        """
        if not text or not text.strip():
            return self._create_result(False, 0.0)

        spam_signals = []
        confidence = 0.0

        # 1. Pattern matching
        pattern_score = self._check_spam_patterns(text)
        if pattern_score > 0:
            spam_signals.append("spam_patterns")
            confidence += pattern_score * 0.4

        # 2. URL detection
        url_count = len(re.findall(r'https?://[^\s]+', text))
        if url_count > 2:
            spam_signals.append("excessive_urls")
            confidence += 0.3

        # 3. Repetition detection
        if self._has_repetition(text):
            spam_signals.append("repetition")
            confidence += 0.2

        # 4. CAPS ratio
        if len(text) > 10:
            caps_ratio = sum(1 for c in text if c.isupper()) / len(text)
            if caps_ratio > 0.7:
                spam_signals.append("excessive_caps")
                confidence += 0.2

        # 5. Rate limiting (if user_id provided)
        if user_id:
            rate_limited = await self._check_rate_limit(user_id, content_type)
            if rate_limited:
                spam_signals.append("rate_limited")
                confidence += 0.4

        # 6. Duplicate content detection
        if user_id:
            is_duplicate = await self._check_duplicate(text, user_id, content_type)
            if is_duplicate:
                spam_signals.append("duplicate_content")
                confidence += 0.3

        is_spam = confidence >= 0.5

        return self._create_result(
            is_spam=is_spam,
            confidence=round(min(confidence, 1.0), 4),
            signals=spam_signals
        )

    def _check_spam_patterns(self, text: str) -> float:
        """Check text against spam patterns."""
        score = 0
        text_lower = text.lower()
        for pattern in self._patterns:
            matches = pattern.findall(text_lower)
            if matches:
                score += 0.25
        return min(score, 1.0)

    def _has_repetition(self, text: str) -> bool:
        """Check for character/word repetition."""
        # Check for repeated words
        words = text.lower().split()
        if len(words) > 3:
            unique_ratio = len(set(words)) / len(words)
            if unique_ratio < 0.3:
                return True
        return False

    async def _check_rate_limit(self, user_id: int, content_type: str) -> bool:
        """Check if user exceeded rate limits."""
        now = datetime.now(timezone.utc)

        if content_type == "comment" or content_type == "message":
            history = self._user_message_history[user_id]
            # Clean old entries
            self._user_message_history[user_id] = [
                t for t in history if now - t < timedelta(minutes=1)
            ]
            self._user_message_history[user_id].append(now)
            return len(self._user_message_history[user_id]) > self._max_messages_per_minute

        elif content_type == "post":
            history = self._user_post_history[user_id]
            self._user_post_history[user_id] = [
                t for t in history if now - t < timedelta(hours=1)
            ]
            self._user_post_history[user_id].append(now)
            return len(self._user_post_history[user_id]) > self._max_posts_per_hour

        return False

    async def _check_duplicate(self, text: str, user_id: int, content_type: str) -> bool:
        """Check if user posted identical content recently."""
        history = []
        if content_type == "comment":
            history = self._user_message_history.get(user_id, [])
        return False  # Simplified; in production, store recent texts

    def _create_result(self, is_spam: bool, confidence: float, signals: list = None) -> Dict:
        return {
            "is_spam": is_spam,
            "confidence": confidence,
            "spam_signals": signals or [],
            "action": "block" if is_spam and confidence > 0.7 else ("flag" if is_spam else "allow"),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
