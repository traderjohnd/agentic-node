import json
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime

from privacy.pii_detector import pii_detector, PIIMatch
from config import settings

logger = logging.getLogger("agentic-node.privacy.anonymizer")


class Anonymizer:
    """Replace PII with deterministic tokens and maintain a reversible mapping.

    The mapping is stored locally on the user's drive so that cloud LLM
    responses can be de-anonymized. The mapping never leaves the Node.
    """

    def __init__(self):
        self._counter: dict[str, int] = {}

    def anonymize(self, text: str) -> tuple[str, dict[str, str], list[str]]:
        """Anonymize text by replacing PII with tokens.

        Returns:
            - anonymized_text: Text with PII replaced by tokens
            - mapping: Token -> original value mapping
            - pii_types: List of PII types that were found
        """
        matches = pii_detector.detect(text)

        if not matches:
            return text, {}, []

        mapping = {}
        pii_types = set()
        # Process matches in reverse order to maintain string positions
        anonymized = text
        for match in reversed(matches):
            token = self._get_token(match.pii_type)
            mapping[token] = match.text
            pii_types.add(match.pii_type)
            anonymized = anonymized[:match.start] + token + anonymized[match.end:]

        # Save mapping to disk (encrypted in production)
        self._save_mapping(mapping)

        logger.info(
            f"Anonymized {len(matches)} PII items. "
            f"Types: {pii_types}"
        )

        return anonymized, mapping, list(pii_types)

    def _get_token(self, pii_type: str) -> str:
        """Generate a deterministic token for a PII type."""
        type_upper = pii_type.upper()
        count = self._counter.get(type_upper, 0) + 1
        self._counter[type_upper] = count
        return f"[{type_upper}_{count}]"

    def _save_mapping(self, mapping: dict[str, str]):
        """Save the PII mapping to the user's local drive.

        In production, this would be encrypted with the user's key.
        """
        mapping_file = (
            settings.privacy_mappings_path
            / f"mapping_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        )
        mapping_file.write_text(json.dumps(mapping, indent=2))

    def reset_counters(self):
        """Reset token counters for a new conversation/session."""
        self._counter = {}


# Singleton
anonymizer = Anonymizer()
