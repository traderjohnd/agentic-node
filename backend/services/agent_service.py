import logging
from typing import AsyncGenerator

from models.schemas import (
    ChatResponse, SourceCitation, PrivacyReport,
    LLMTier, SourceType,
)
from services.rag_service import rag_service
from services.llm_service import llm_service
from services.privacy_service import privacy_service
from config import settings

logger = logging.getLogger("agentic-node.agent")


class AgentService:
    """The Conductor - Orchestrates the entire Agentic Node pipeline.

    Flow:
    1. Receive user query
    2. Retrieve relevant context from RAG (The Anchor)
    3. Decide: local or cloud LLM?
    4. If cloud: run Privacy Agent (The Guard) to sanitize context
    5. Send to appropriate LLM (The Brain)
    6. If cloud: de-anonymize the response
    7. Return response with sources and privacy report
    """

    async def process_query(
        self,
        query: str,
        conversation_history: list[dict] = None,
        llm_tier: LLMTier = LLMTier.AUTO,
    ) -> ChatResponse:
        """Process a user query through the full pipeline."""

        # Step 1: Retrieve relevant context from RAG
        retrieved_chunks = await rag_service.retrieve(query)

        # Build context string from retrieved chunks
        context_parts = []
        sources = []
        for chunk in retrieved_chunks:
            context_parts.append(
                f"[Source: {chunk['source_name']}] {chunk['text']}"
            )
            sources.append(SourceCitation(
                source_name=chunk["source_name"],
                source_type=chunk.get("source_type", "local_file"),
                chunk_text=chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"],
                page_number=chunk.get("page_number"),
                similarity_score=chunk["similarity_score"],
            ))

        context = "\n\n".join(context_parts)

        # Step 2: Determine LLM tier
        tier = self._decide_tier(query, llm_tier, context)

        # Step 3: Process through appropriate path
        privacy_report = None

        if tier == LLMTier.CLOUD:
            # Privacy Agent sanitizes context before sending to cloud
            privacy_result = privacy_service.sanitize_for_cloud(context)

            # Also sanitize the query itself
            query_privacy = privacy_service.sanitize_for_cloud(query)
            sanitized_query = query_privacy.sanitized_text

            # Merge mappings
            full_mapping = {**privacy_result.mapping, **query_privacy.mapping}
            all_pii_types = list(set(
                privacy_result.pii_types_found + query_privacy.pii_types_found
            ))
            total_pii = privacy_result.pii_count + query_privacy.pii_count

            # Send sanitized data to cloud LLM
            response = await llm_service.generate(
                prompt=sanitized_query,
                context=privacy_result.sanitized_text,
                tier=LLMTier.CLOUD,
                conversation_history=conversation_history,
            )

            # De-anonymize the response locally
            response = privacy_service.restore_response(response, full_mapping)

            privacy_report = PrivacyReport(
                tier_used=LLMTier.CLOUD,
                pii_items_detected=total_pii,
                pii_types_found=all_pii_types,
                data_sent_externally=True,
                anonymized_fields=[f"{t}: {c}" for t, c in full_mapping.items()],
            )

        else:
            # Local LLM - full context stays in the Node
            response = await llm_service.generate(
                prompt=query,
                context=context,
                tier=LLMTier.LOCAL,
                conversation_history=conversation_history,
            )

            privacy_report = PrivacyReport(
                tier_used=LLMTier.LOCAL,
                pii_items_detected=0,
                pii_types_found=[],
                data_sent_externally=False,
                anonymized_fields=[],
            )

        return ChatResponse(
            response=response,
            sources=sources,
            privacy_report=privacy_report,
            conversation_id="",  # Set by the router
        )

    async def process_query_stream(
        self,
        query: str,
        conversation_history: list[dict] = None,
        llm_tier: LLMTier = LLMTier.AUTO,
    ) -> AsyncGenerator[dict, None]:
        """Stream a response through the pipeline."""

        # Retrieve context
        retrieved_chunks = await rag_service.retrieve(query)

        context_parts = []
        sources = []
        for chunk in retrieved_chunks:
            context_parts.append(
                f"[Source: {chunk['source_name']}] {chunk['text']}"
            )
            sources.append({
                "source_name": chunk["source_name"],
                "source_type": chunk.get("source_type", "local_file"),
                "chunk_text": chunk["text"][:200],
                "page_number": chunk.get("page_number"),
                "similarity_score": chunk["similarity_score"],
            })

        context = "\n\n".join(context_parts)

        # Determine tier
        tier = self._decide_tier(query, llm_tier, context)

        # Send sources first
        yield {"type": "sources", "sources": sources}

        # Process based on tier
        mapping = {}
        if tier == LLMTier.CLOUD:
            privacy_result = privacy_service.sanitize_for_cloud(context)
            query_privacy = privacy_service.sanitize_for_cloud(query)
            mapping = {**privacy_result.mapping, **query_privacy.mapping}

            yield {
                "type": "privacy_report",
                "tier": "cloud",
                "pii_count": privacy_result.pii_count + query_privacy.pii_count,
                "pii_types": list(set(
                    privacy_result.pii_types_found + query_privacy.pii_types_found
                )),
                "data_sent_externally": True,
            }

            async for token in llm_service.generate_stream(
                prompt=query_privacy.sanitized_text,
                context=privacy_result.sanitized_text,
                tier=LLMTier.CLOUD,
            ):
                # De-anonymize tokens as they come
                clean_token = privacy_service.restore_response(token, mapping)
                yield {"type": "token", "content": clean_token}
        else:
            yield {
                "type": "privacy_report",
                "tier": "local",
                "pii_count": 0,
                "pii_types": [],
                "data_sent_externally": False,
            }

            async for token in llm_service.generate_stream(
                prompt=query,
                context=context,
                tier=LLMTier.LOCAL,
            ):
                yield {"type": "token", "content": token}

        yield {"type": "done", "conversation_id": ""}

    def _decide_tier(
        self, query: str, requested_tier: LLMTier, context: str
    ) -> LLMTier:
        """Decide which LLM tier to use.

        AUTO mode uses heuristics:
        - If no cloud API key: always local
        - If query is complex (long, multi-part): prefer cloud
        - If context is large: prefer cloud (better reasoning)
        - Default: local (privacy-first)
        """
        if requested_tier != LLMTier.AUTO:
            return requested_tier

        # No cloud key = local only
        if not settings.is_cloud_llm_configured():
            return LLMTier.LOCAL

        # Heuristics for AUTO mode
        query_words = len(query.split())
        has_complex_indicators = any(word in query.lower() for word in [
            "analyze", "compare", "explain", "summarize", "recommend",
            "strategy", "plan", "evaluate", "assess", "comprehensive",
        ])

        if query_words > 50 or has_complex_indicators:
            logger.info("AUTO tier: routing to CLOUD (complex query)")
            return LLMTier.CLOUD

        # Default to local for privacy
        logger.info("AUTO tier: routing to LOCAL (privacy-first default)")
        return LLMTier.LOCAL


# Singleton
agent_service = AgentService()
