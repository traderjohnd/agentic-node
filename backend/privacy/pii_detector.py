import re
import logging
from dataclasses import dataclass

logger = logging.getLogger("agentic-node.privacy.detector")


@dataclass
class PIIMatch:
    """A detected PII item."""
    text: str
    pii_type: str
    start: int
    end: int


class PIIDetector:
    """Detect personally identifiable information (PII) in text.

    Uses regex patterns for structured PII (SSN, phone, email, etc.)
    and spaCy NER for unstructured PII (names, organizations, locations).
    """

    # Regex patterns for common PII types
    PATTERNS = {
        "ssn": r'\b\d{3}-?\d{2}-?\d{4}\b',
        "credit_card": r'\b(?:\d{4}[-\s]?){3}\d{4}\b',
        "phone": r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b',
        "email": r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        "ip_address": r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
        "date_of_birth": r'\b(?:0[1-9]|1[0-2])[/-](?:0[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b',
        "account_number": r'\b(?:account|acct)[\s#:]*\d{6,}\b',
        "routing_number": r'\b(?:routing|aba)[\s#:]*\d{9}\b',
    }

    def __init__(self):
        self._nlp = None

    def _get_nlp(self):
        """Lazy-load spaCy model."""
        if self._nlp is None:
            try:
                import spacy
                self._nlp = spacy.load("en_core_web_sm")
            except Exception as e:
                logger.warning(f"spaCy model not available: {e}. Using regex-only PII detection.")
                self._nlp = False  # Mark as unavailable
        return self._nlp

    def detect(self, text: str) -> list[PIIMatch]:
        """Detect all PII in the given text."""
        matches = []

        # Regex-based detection
        for pii_type, pattern in self.PATTERNS.items():
            for match in re.finditer(pattern, text, re.IGNORECASE):
                matches.append(PIIMatch(
                    text=match.group(),
                    pii_type=pii_type,
                    start=match.start(),
                    end=match.end(),
                ))

        # NER-based detection (names, organizations, locations)
        nlp = self._get_nlp()
        if nlp:
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ in {"PERSON", "ORG", "GPE", "LOC", "FAC"}:
                    pii_type_map = {
                        "PERSON": "person_name",
                        "ORG": "organization",
                        "GPE": "location",
                        "LOC": "location",
                        "FAC": "facility",
                    }
                    matches.append(PIIMatch(
                        text=ent.text,
                        pii_type=pii_type_map.get(ent.label_, "entity"),
                        start=ent.start_char,
                        end=ent.end_char,
                    ))

        # Sort by position and deduplicate overlapping matches
        matches.sort(key=lambda m: m.start)
        matches = self._deduplicate(matches)

        if matches:
            types_found = set(m.pii_type for m in matches)
            logger.info(f"Detected {len(matches)} PII items: {types_found}")

        return matches

    def _deduplicate(self, matches: list[PIIMatch]) -> list[PIIMatch]:
        """Remove overlapping matches, keeping the longer one."""
        if not matches:
            return []

        result = [matches[0]]
        for match in matches[1:]:
            if match.start >= result[-1].end:
                result.append(match)
            elif len(match.text) > len(result[-1].text):
                result[-1] = match

        return result


# Singleton
pii_detector = PIIDetector()
