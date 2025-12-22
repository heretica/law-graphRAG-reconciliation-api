"""
Grand Débat National - Specialized GraphRAG Pipeline

This module provides a specialized GraphRAG implementation for processing
"Cahiers de doléances" from the Grand Débat National (2019).

It adapts the nano_graphrag pipeline to:
1. Use contribution-based chunking (split by '____' delimiter)
2. Extract domain-specific entities (Opinion, Proposition, Doleance, etc.)
3. Use typed relationships matching the Grand Débat ontology
4. Auto-generate Citoyen nodes from contribution metadata
"""

import os
import re
import json
import asyncio
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Callable, Union
from collections import defaultdict

from .graphrag import GraphRAG
from ._llm import gpt_4o_mini_complete
from ._op import (
    chunking_by_contribution,
    get_chunks_by_contribution,
    _merge_nodes_then_upsert,
    _merge_edges_then_upsert,
)
from ._utils import (
    logger,
    clean_str,
    compute_mdhash_id,
    split_string_by_multi_markers,
    pack_user_ass_to_openai_messages,
)
from .base import (
    BaseGraphStorage,
    BaseKVStorage,
    BaseVectorStorage,
    TextChunkSchema,
)
from .prompt import GRAPH_FIELD_SEP, PROMPTS
from .entity_extraction.grand_debat_module import (
    ENTITY_TYPES,
    EXTRACTABLE_ENTITY_TYPES,
    RELATIONSHIP_TYPES,
    THEMATIQUES,
    Citoyen,
    Contribution,
    Consultation,
    Opinion,
    Proposition,
    Doleance,
    Verbatim,
    Thematique,
    TypedRelationship,
    generate_id,
    parse_contribution_header,
    extract_commune_from_filename,
    detect_thematiques,
)


# =============================================================================
# GRAND DÉBAT ENTITY EXTRACTION
# =============================================================================

async def _handle_grand_debat_entity_extraction(
    record_attributes: list[str],
    chunk_key: str,
    contribution_metadata: dict,
) -> Optional[dict]:
    """
    Parse a single entity record from Grand Débat extraction output.
    Format: ("entity", type, name, properties_json)
    """
    if len(record_attributes) < 4 or record_attributes[0] != '"entity"':
        return None

    entity_type = clean_str(record_attributes[1].strip('"').upper())
    entity_name = clean_str(record_attributes[2].strip('"'))

    if not entity_name.strip():
        return None

    # Parse properties JSON if present
    properties = {}
    if len(record_attributes) >= 4:
        try:
            props_str = record_attributes[3].strip()
            if props_str.startswith('{'):
                properties = json.loads(props_str)
        except json.JSONDecodeError:
            properties = {"description": record_attributes[3]}

    # Generate unique entity ID
    entity_id = generate_id(entity_type, entity_name)

    return {
        "entity_id": entity_id,
        "entity_name": entity_name,
        "entity_type": entity_type,
        "properties": properties,
        "source_id": chunk_key,
        "commune": contribution_metadata.get("commune"),
        "contribution_number": contribution_metadata.get("contribution_number"),
    }


async def _handle_grand_debat_relationship_extraction(
    record_attributes: list[str],
    chunk_key: str,
) -> Optional[dict]:
    """
    Parse a single relationship record from Grand Débat extraction output.
    Format: ("relationship", source, target, relation_type, weight)
    """
    if len(record_attributes) < 5 or record_attributes[0] != '"relationship"':
        return None

    source = clean_str(record_attributes[1].strip('"'))
    target = clean_str(record_attributes[2].strip('"'))
    relation_type = clean_str(record_attributes[3].strip('"').upper())

    try:
        weight = float(record_attributes[4]) if len(record_attributes) > 4 else 1.0
    except (ValueError, IndexError):
        weight = 1.0

    if not source.strip() or not target.strip():
        return None

    return {
        "src_id": source,
        "tgt_id": target,
        "relationship_type": relation_type,
        "weight": weight,
        "source_id": chunk_key,
    }


async def extract_grand_debat_entities(
    chunks: dict[str, dict],
    knowledge_graph_inst: BaseGraphStorage,
    entity_vdb: BaseVectorStorage,
    tokenizer_wrapper,
    global_config: dict,
) -> Union[BaseGraphStorage, None]:
    """
    Extract entities and relationships from Grand Débat contributions.

    This function:
    1. Creates Citoyen and Contribution nodes from metadata
    2. Extracts content entities (Opinion, Proposition, Doleance, etc.)
    3. Creates typed relationships between entities
    """
    use_llm_func: callable = global_config["best_model_func"]
    entity_extract_max_gleaning = global_config.get("entity_extract_max_gleaning", 1)

    ordered_chunks = list(chunks.items())

    # Grand Débat specific prompt
    entity_extract_prompt = PROMPTS["grand_debat_extraction"]
    context_base = {
        "tuple_delimiter": PROMPTS["DEFAULT_TUPLE_DELIMITER"],
        "record_delimiter": PROMPTS["DEFAULT_RECORD_DELIMITER"],
        "completion_delimiter": PROMPTS["DEFAULT_COMPLETION_DELIMITER"],
    }
    continue_prompt = PROMPTS["grand_debat_continue_extraction"]
    if_loop_prompt = PROMPTS["grand_debat_if_loop_extraction"]

    already_processed = 0
    already_entities = 0
    already_relations = 0

    # Semaphore to limit concurrent API calls (avoid rate limiting)
    max_concurrent = global_config.get("max_concurrent_extractions", 3)
    semaphore = asyncio.Semaphore(max_concurrent)

    # Track all extracted data
    all_citoyens = {}
    all_contributions = {}
    all_entities = defaultdict(list)
    all_relationships = defaultdict(list)

    async def _process_single_contribution(chunk_key_dp: tuple[str, dict]):
        nonlocal already_processed, already_entities, already_relations

        # Use semaphore to limit concurrent API calls
        async with semaphore:
            chunk_key = chunk_key_dp[0]
            chunk_data = chunk_key_dp[1]
            content = chunk_data["content"]

            # Extract contribution metadata
            contribution_metadata = {
                "commune": chunk_data.get("commune", "Unknown"),
                "contribution_number": chunk_data.get("contribution_number", 0),
                "demographic": chunk_data.get("demographic"),
                "contribution_type": chunk_data.get("contribution_type"),
            }

            # Create Citoyen node from metadata
            citoyen_id = f"citoyen-{contribution_metadata['commune']}-{contribution_metadata['contribution_number']}"
            citoyen = Citoyen(
                citoyenId=citoyen_id,
                codePostal=None,  # Could be extracted from commune mapping
                demographic=contribution_metadata.get("demographic"),
            )

            # Create Contribution node
            contribution_id = f"contribution-{contribution_metadata['commune']}-{contribution_metadata['contribution_number']}"
            contribution = Contribution(
                contributionId=contribution_id,
                texte=content[:500] + "..." if len(content) > 500 else content,  # Truncate for storage
                commune=contribution_metadata["commune"],
                contributionNumber=contribution_metadata["contribution_number"],
                manuscritType=contribution_metadata.get("contribution_type"),
            )

            # Prepare extraction prompt
            hint_prompt = entity_extract_prompt.format(
                **context_base,
                input_text=content,
                commune=contribution_metadata["commune"],
                demographic=contribution_metadata.get("demographic", "non spécifié"),
                contribution_number=contribution_metadata["contribution_number"],
            )

            # Call LLM for entity extraction
            final_result = await use_llm_func(hint_prompt)
            if isinstance(final_result, list):
                final_result = final_result[0]["text"]

            # Gleaning loop for completeness
            history = pack_user_ass_to_openai_messages(hint_prompt, final_result, using_amazon_bedrock=False)
            for now_glean_index in range(entity_extract_max_gleaning):
                glean_result = await use_llm_func(continue_prompt, history_messages=history)
                history += pack_user_ass_to_openai_messages(continue_prompt, glean_result, using_amazon_bedrock=False)
                final_result += glean_result

                if now_glean_index == entity_extract_max_gleaning - 1:
                    break

                if_loop_result: str = await use_llm_func(if_loop_prompt, history_messages=history)
                if_loop_result = if_loop_result.strip().strip('"').strip("'").lower()
                if if_loop_result not in ["yes", "oui"]:
                    break

            # Parse extraction results
            records = split_string_by_multi_markers(
                final_result,
                [context_base["record_delimiter"], context_base["completion_delimiter"]],
            )

            maybe_entities = defaultdict(list)
            maybe_relationships = defaultdict(list)

            for record in records:
                record_match = re.search(r"\((.*)\)", record)
                if record_match is None:
                    continue
                record_content = record_match.group(1)
                record_attributes = split_string_by_multi_markers(
                    record_content, [context_base["tuple_delimiter"]]
                )

                # Try entity extraction
                entity_data = await _handle_grand_debat_entity_extraction(
                    record_attributes, chunk_key, contribution_metadata
                )
                if entity_data is not None:
                    maybe_entities[entity_data["entity_name"]].append(entity_data)
                    continue

                # Try relationship extraction
                relationship_data = await _handle_grand_debat_relationship_extraction(
                    record_attributes, chunk_key
                )
                if relationship_data is not None:
                    key = (relationship_data["src_id"], relationship_data["tgt_id"])
                    maybe_relationships[key].append(relationship_data)

            # Auto-detect thematiques from content
            detected_thematiques = detect_thematiques(content)
            for theme in detected_thematiques:
                theme_id = f"thematique-{theme.lower()}"
                theme_entity = {
                    "entity_id": theme_id,
                    "entity_name": theme,
                    "entity_type": "THEMATIQUE",
                    "properties": {"nom": theme},
                    "source_id": chunk_key,
                }
                maybe_entities[theme].append(theme_entity)

                # Create relationship: Contribution -> Thematique
                key = (contribution_id, theme_id)
                maybe_relationships[key].append({
                    "src_id": contribution_id,
                    "tgt_id": theme_id,
                    "relationship_type": "ABORDE",
                    "weight": 0.8,
                    "source_id": chunk_key,
                })

            already_processed += 1
            already_entities += len(maybe_entities)
            already_relations += len(maybe_relationships)

            now_ticks = PROMPTS["process_tickers"][
                already_processed % len(PROMPTS["process_tickers"])
            ]
            print(
                f"{now_ticks} Processed {already_processed}/{len(ordered_chunks)} contributions, "
                f"{already_entities} entities, {already_relations} relations\r",
                end="",
                flush=True,
            )

            return {
                "citoyen": citoyen,
                "contribution": contribution,
                "entities": dict(maybe_entities),
                "relationships": dict(maybe_relationships),
                "contribution_id": contribution_id,
                "citoyen_id": citoyen_id,
            }

    # Process contributions within a file in PARALLEL (this is fine)
    # The rate limiting happens at the FILE level, not contribution level
    results = await asyncio.gather(*[_process_single_contribution(c) for c in ordered_chunks])
    print()  # Clear progress bar

    # Merge and upsert all data
    for result in results:
        citoyen = result["citoyen"]
        contribution = result["contribution"]
        citoyen_id = result["citoyen_id"]
        contribution_id = result["contribution_id"]

        # Upsert Citoyen node
        await knowledge_graph_inst.upsert_node(
            citoyen_id,
            node_data=citoyen.to_dict(),
        )

        # Upsert Contribution node
        await knowledge_graph_inst.upsert_node(
            contribution_id,
            node_data=contribution.to_dict(),
        )

        # Create SOUMET relationship (Citoyen -> Contribution)
        await knowledge_graph_inst.upsert_edge(
            citoyen_id,
            contribution_id,
            edge_data={
                "relationship_type": "SOUMET",
                "weight": 1.0,
                "source_id": contribution_id,
            },
        )

        # Merge extracted entities
        for entity_name, entity_data_list in result["entities"].items():
            all_entities[entity_name].extend(entity_data_list)

        # Merge relationships
        for rel_key, rel_data_list in result["relationships"].items():
            all_relationships[rel_key].extend(rel_data_list)

    # Upsert all merged entities
    all_entities_data = []
    for entity_name, entity_data_list in all_entities.items():
        if not entity_data_list:
            continue

        # Use most common entity type
        entity_types = [d["entity_type"] for d in entity_data_list]
        entity_type = max(set(entity_types), key=entity_types.count)

        # Merge properties
        merged_properties = {}
        for data in entity_data_list:
            merged_properties.update(data.get("properties", {}))

        # Merge source IDs
        source_ids = list(set(d.get("source_id", "") for d in entity_data_list if d.get("source_id")))

        entity_id = entity_data_list[0].get("entity_id", generate_id(entity_type, entity_name))

        node_data = {
            "entity_type": entity_type,
            "entity_name": entity_name,
            "description": merged_properties.get("description", ""),
            "source_id": GRAPH_FIELD_SEP.join(source_ids),
            **merged_properties,
        }

        await knowledge_graph_inst.upsert_node(entity_id, node_data=node_data)
        all_entities_data.append({"entity_name": entity_name, **node_data})

    # Upsert all relationships
    for (src_id, tgt_id), rel_data_list in all_relationships.items():
        if not rel_data_list:
            continue

        # Use most common relationship type
        rel_types = [d.get("relationship_type", "RELATED_TO") for d in rel_data_list]
        rel_type = max(set(rel_types), key=rel_types.count)

        # Sum weights
        total_weight = sum(d.get("weight", 1.0) for d in rel_data_list)

        # Merge source IDs
        source_ids = list(set(d.get("source_id", "") for d in rel_data_list if d.get("source_id")))

        # Ensure nodes exist
        for node_id in [src_id, tgt_id]:
            if not await knowledge_graph_inst.has_node(node_id):
                await knowledge_graph_inst.upsert_node(
                    node_id,
                    node_data={
                        "entity_type": "UNKNOWN",
                        "entity_name": node_id,
                        "source_id": GRAPH_FIELD_SEP.join(source_ids),
                    },
                )

        await knowledge_graph_inst.upsert_edge(
            src_id,
            tgt_id,
            edge_data={
                "relationship_type": rel_type,
                "weight": total_weight,
                "source_id": GRAPH_FIELD_SEP.join(source_ids),
            },
        )

    # Index entities in vector DB
    if entity_vdb is not None and all_entities_data:
        data_for_vdb = {
            compute_mdhash_id(dp["entity_name"], prefix="ent-"): {
                "content": f"{dp['entity_name']} ({dp['entity_type']}): {dp.get('description', '')}",
                "entity_name": dp["entity_name"],
                "entity_type": dp["entity_type"],
            }
            for dp in all_entities_data
        }
        await entity_vdb.upsert(data_for_vdb)

    logger.info(
        f"Extracted {len(all_entities_data)} entities and {len(all_relationships)} relationships"
    )

    return knowledge_graph_inst


# =============================================================================
# GRAND DÉBAT RAG CLASS
# =============================================================================

@dataclass
class GrandDebatRAG(GraphRAG):
    """
    Specialized GraphRAG for Grand Débat National data.

    This class extends GraphRAG to:
    - Use contribution-based chunking
    - Extract domain-specific entities (Opinion, Proposition, Doleance, etc.)
    - Create typed relationships matching the Grand Débat ontology
    - Auto-generate Citoyen nodes from contribution metadata

    Usage:
        rag = GrandDebatRAG(working_dir="./grand_debat_index")
        await rag.process_cahier("/path/to/cahier.txt")
        result = await rag.aquery("Quelles sont les principales doléances?")
    """

    # Override default entity types
    entity_types: list[str] = field(default_factory=lambda: EXTRACTABLE_ENTITY_TYPES)

    # Use gpt-4o-mini by default (cheaper and less rate-limited)
    best_model_func: callable = field(default=gpt_4o_mini_complete)
    cheap_model_func: callable = field(default=gpt_4o_mini_complete)

    async def process_cahier(self, file_path: str) -> None:
        """
        Process a single "Cahier de doléances" file.

        Args:
            file_path: Path to the .txt file containing the cahier
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        commune_name = extract_commune_from_filename(str(file_path))
        logger.info(f"Processing cahier from {commune_name}")

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Insert with commune metadata
        await self.ainsert(
            content,
            metadata={"commune": commune_name, "file_path": str(file_path)}
        )

    async def process_directory(self, directory_path: str, pattern: str = "*.txt") -> None:
        """
        Process all cahiers in a directory.

        Args:
            directory_path: Path to directory containing cahier files
            pattern: Glob pattern to match files (default: "*.txt")
        """
        directory = Path(directory_path)
        if not directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        files = list(directory.glob(pattern))
        logger.info(f"Found {len(files)} files to process")

        for file_path in files:
            try:
                await self.process_cahier(str(file_path))
            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
                continue

    async def ainsert(
        self,
        doc: str,
        metadata: Optional[dict] = None,
    ) -> None:
        """
        Insert a document using Grand Débat specific processing.

        Overrides the base ainsert to use contribution-based chunking
        and domain-specific entity extraction.

        Creates the same folder structure as the default GraphRAG:
        - kv_store_full_docs.json
        - kv_store_text_chunks.json
        - graph_chunk_entity_relation.graphml
        - vdb_entities.json
        - etc.
        """
        # Call parent's start hook (initializes graph storage)
        await self._insert_start()

        try:
            # Create document record
            doc_key = compute_mdhash_id(doc[:100], prefix="doc-")
            if metadata:
                doc_key = f"{metadata.get('commune', 'unknown')}-{doc_key}"

            new_docs = {
                doc_key: {
                    "content": doc,
                    "metadata": metadata or {},
                }
            }

            # Get contribution-based chunks
            inserting_chunks = get_chunks_by_contribution(
                new_docs,
                tokenizer_wrapper=self.tokenizer_wrapper,
                contribution_delimiter="____",
            )

            if not inserting_chunks:
                logger.warning("No contributions found in document")
                return

            logger.info(f"[New Chunks] inserting {len(inserting_chunks)} contributions")

            # Index chunks for naive RAG (before entity extraction)
            if self.enable_naive_rag and self.chunks_vdb is not None:
                logger.info("Insert chunks for naive RAG")
                chunks_for_vdb = {
                    k: {"content": v["content"], "id": k}
                    for k, v in inserting_chunks.items()
                }
                await self.chunks_vdb.upsert(chunks_for_vdb)

            # Drop community reports for fresh rebuild
            await self.community_reports.drop()

            # Extract entities using Grand Débat specific extraction
            logger.info("[Entity Extraction]...")
            maybe_new_kg = await extract_grand_debat_entities(
                inserting_chunks,
                self.chunk_entity_relation_graph,
                self.entities_vdb,
                self.tokenizer_wrapper,
                self._get_global_config(),
            )

            if maybe_new_kg is not None:
                self.chunk_entity_relation_graph = maybe_new_kg

                # Clustering and community reports
                logger.info("[Community Report]...")
                try:
                    await self.chunk_entity_relation_graph.clustering(
                        self.graph_cluster_algorithm
                    )
                    from ._op import generate_community_report
                    from dataclasses import asdict
                    await generate_community_report(
                        self.community_reports,
                        self.chunk_entity_relation_graph,
                        self.tokenizer_wrapper,
                        asdict(self)
                    )
                except Exception as e:
                    logger.warning(f"Community report generation failed (non-critical): {e}")
                    # Continue - the graph data is already saved, community reports are optional

            # Store full document and chunks
            await self.full_docs.upsert(new_docs)
            await self.text_chunks.upsert(inserting_chunks)

            logger.info(f"Inserted document with {len(inserting_chunks)} contributions")

        finally:
            # CRITICAL: Call parent's done hook to persist all data to disk
            # This writes:
            # - kv_store_*.json files
            # - graph_chunk_entity_relation.graphml
            # - vdb_*.json files
            await self._insert_done()

    def _get_global_config(self) -> dict:
        """Get global config for extraction functions."""
        return {
            "best_model_func": self.best_model_func,
            "cheap_model_func": self.cheap_model_func,
            "best_model_max_token_size": self.best_model_max_token_size,
            "cheap_model_max_token_size": self.cheap_model_max_token_size,
            "entity_extract_max_gleaning": self.entity_extract_max_gleaning,
            "entity_summary_to_max_tokens": self.entity_summary_to_max_tokens,
            "convert_response_to_json_func": self.convert_response_to_json_func,
            "special_community_report_llm_kwargs": getattr(
                self, "special_community_report_llm_kwargs", {}
            ),
            "addon_params": getattr(self, "addon_params", {}),
        }


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

async def process_cahiers_de_doleances(
    input_directory: str,
    output_directory: str,
    llm_func: Callable = None,
    embedding_func: Callable = None,
    file_pattern: str = "*.txt",
) -> GrandDebatRAG:
    """
    Process all "Cahiers de doléances" in a directory.

    Args:
        input_directory: Directory containing the cahier .txt files
        output_directory: Directory for the GraphRAG index
        llm_func: LLM function for extraction (optional)
        embedding_func: Embedding function (optional)
        file_pattern: Glob pattern for files to process

    Returns:
        Configured GrandDebatRAG instance with processed data
    """
    rag = GrandDebatRAG(
        working_dir=output_directory,
        best_model_func=llm_func,
        embedding_func=embedding_func,
    )

    await rag.process_directory(input_directory, pattern=file_pattern)

    return rag
