import logging

logger = logging.getLogger("agentic-node.privacy.de_anonymizer")


class DeAnonymizer:
    """Re-inject original PII values into cloud LLM responses.

    After the cloud LLM generates a response using anonymized tokens
    (e.g., [PERSON_1], [ORG_2]), this service replaces those tokens
    with the original values using the mapping stored locally.

    This is the final step in the privacy pipeline:
    1. User asks question with personal data
    2. Privacy Agent anonymizes the context
    3. Cloud LLM generates response with tokens
    4. De-anonymizer restores original values
    """

    def de_anonymize(self, text: str, mapping: dict[str, str]) -> str:
        """Replace anonymization tokens with original values."""
        if not mapping:
            return text

        result = text
        replacements = 0
        for token, original in mapping.items():
            if token in result:
                result = result.replace(token, original)
                replacements += 1

        if replacements:
            logger.info(f"De-anonymized {replacements} tokens in response")

        return result


# Singleton
de_anonymizer = DeAnonymizer()
