import logging
from dataclasses import dataclass

from privacy.anonymizer import anonymizer
from privacy.de_anonymizer import de_anonymizer

logger = logging.getLogger("agentic-node.privacy")


@dataclass
class PrivacyResult:
    """Result of privacy processing."""
    sanitized_text: str
    mapping: dict[str, str]
    pii_types_found: list[str]
    pii_count: int


class PrivacyService:
    """The Privacy Agent (The Guard).

    Sits between the RAG pipeline and the Cloud LLM to ensure
    no raw PII leaves the Agentic Node.

    Flow:
    1. RAG retrieves relevant chunks (with PII)
    2. Privacy Agent strips/anonymizes PII
    3. Sanitized context goes to Cloud LLM
    4. Cloud LLM responds with tokens ([PERSON_1], etc.)
    5. Privacy Agent de-anonymizes the response locally
    """

    def sanitize_for_cloud(self, text: str) -> PrivacyResult:
        """Sanitize text before sending to cloud LLM.

        Replaces all detected PII with deterministic tokens.
        Maintains a mapping so responses can be de-anonymized.
        """
        anonymizer.reset_counters()
        sanitized_text, mapping, pii_types = anonymizer.anonymize(text)

        logger.info(
            f"Privacy Agent: sanitized {len(mapping)} PII items "
            f"before cloud transmission"
        )

        return PrivacyResult(
            sanitized_text=sanitized_text,
            mapping=mapping,
            pii_types_found=pii_types,
            pii_count=len(mapping),
        )

    def restore_response(self, response: str, mapping: dict[str, str]) -> str:
        """De-anonymize a cloud LLM response using the stored mapping.

        Replaces tokens like [PERSON_1] back to the original values.
        This happens locally - the mapping never leaves the Node.
        """
        return de_anonymizer.de_anonymize(response, mapping)


# Singleton
privacy_service = PrivacyService()
