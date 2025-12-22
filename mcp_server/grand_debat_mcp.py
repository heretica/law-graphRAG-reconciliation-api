"""
Grand Débat National MCP Server

MCP (Model Context Protocol) server that exposes GraphRAG capabilities
for the Grand Débat National "Cahiers de Doléances" dataset.

This server enables LLMs to:
- Query citizen contributions by commune
- Search across multiple communes
- Retrieve provenance chains for query traceability
- Explore entities and relationships in the knowledge graph

Usage:
    Run with: python -m mcp_server.grand_debat_mcp
    Or use with MCP Inspector: npx @modelcontextprotocol/inspector python -m mcp_server.grand_debat_mcp
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    CallToolResult,
)
from pydantic import BaseModel, Field

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("grand-debat-mcp")

# Get the base path for commune data
def get_commune_data_base_path() -> str:
    """Get the base path for commune GraphRAG data"""
    # Check for environment variable first
    if data_path := os.environ.get('GRAND_DEBAT_DATA_PATH'):
        return data_path

    # Default to law_data in the project root
    project_root = Path(__file__).parent.parent
    return str(project_root / "law_data")


def list_available_communes() -> list[dict]:
    """List all available commune datasets"""
    base_path = Path(get_commune_data_base_path())
    if not base_path.exists():
        return []

    communes = []
    for item in base_path.iterdir():
        if item.is_dir():
            # Check for essential GraphRAG files
            has_entities = (item / "vdb_entities.json").exists()
            has_graph = (item / "graph_chunk_entity_relation.graphml").exists()
            has_chunks = (item / "kv_store_text_chunks.json").exists()
            has_communities = (item / "kv_store_community_reports.json").exists()

            if has_entities or has_graph:
                # Count entities and communities
                entity_count = 0
                community_count = 0
                contribution_count = 0

                try:
                    if has_entities:
                        with open(item / "vdb_entities.json", 'r') as f:
                            data = json.load(f)
                            # Handle nano-vectordb format: {embedding_dim, data, matrix}
                            if isinstance(data, dict) and 'data' in data:
                                entity_count = len(data['data'])
                            elif isinstance(data, dict) and '__data__' in data:
                                entity_count = len(data['__data__'])
                            elif isinstance(data, list):
                                entity_count = len(data)

                    if has_communities:
                        with open(item / "kv_store_community_reports.json", 'r') as f:
                            data = json.load(f)
                            community_count = len(data) if isinstance(data, dict) else 0

                    if has_chunks:
                        with open(item / "kv_store_text_chunks.json", 'r') as f:
                            data = json.load(f)
                            contribution_count = len(data) if isinstance(data, dict) else 0

                except Exception as e:
                    logger.warning(f"Error reading stats for {item.name}: {e}")

                communes.append({
                    'id': item.name,
                    'name': item.name.replace('_', ' '),
                    'has_entities': has_entities,
                    'has_graph': has_graph,
                    'has_chunks': has_chunks,
                    'has_communities': has_communities,
                    'entity_count': entity_count,
                    'community_count': community_count,
                    'contribution_count': contribution_count
                })

    return sorted(communes, key=lambda x: x['name'])


def get_commune_path(commune_id: str) -> Optional[Path]:
    """Get the path to a commune's data directory"""
    base_path = Path(get_commune_data_base_path())
    commune_path = base_path / commune_id

    if commune_path.exists() and commune_path.is_dir():
        return commune_path

    # Try with underscores replaced by spaces
    alt_id = commune_id.replace(' ', '_')
    alt_path = base_path / alt_id
    if alt_path.exists():
        return alt_path

    return None


async def query_commune_graphrag(
    commune_id: str,
    query: str,
    mode: str = "local"
) -> dict:
    """
    Execute a GraphRAG query on a commune's knowledge graph.

    Args:
        commune_id: The commune identifier
        query: The query string
        mode: Query mode - "local" (entities) or "global" (communities)

    Returns:
        Query result with answer and provenance information
    """
    commune_path = get_commune_path(commune_id)
    if not commune_path:
        return {
            "success": False,
            "error": f"Commune '{commune_id}' not found",
            "available_communes": [c['id'] for c in list_available_communes()[:10]]
        }

    try:
        # Import GraphRAG dynamically to avoid import issues
        import sys
        project_root = Path(__file__).parent.parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))

        from nano_graphrag import GraphRAG, QueryParam
        from nano_graphrag._llm import gpt_4o_mini_complete

        # Create GraphRAG instance for this commune
        rag = GraphRAG(
            working_dir=str(commune_path),
            best_model_func=gpt_4o_mini_complete,
            cheap_model_func=gpt_4o_mini_complete,
        )

        # Execute query (use aquery for async context)
        result = await rag.aquery(query, param=QueryParam(mode=mode))

        # Load additional context
        entities = []
        communities = []

        # Load entities for provenance
        entities_file = commune_path / "vdb_entities.json"
        if entities_file.exists():
            with open(entities_file, 'r') as f:
                entities_data = json.load(f)
                if isinstance(entities_data, dict) and '__data__' in entities_data:
                    entities = list(entities_data['__data__'].keys())[:20]

        # Load communities for provenance
        communities_file = commune_path / "kv_store_community_reports.json"
        if communities_file.exists():
            with open(communities_file, 'r') as f:
                communities_data = json.load(f)
                if isinstance(communities_data, dict):
                    communities = [
                        {"id": k, "title": v.get("title", k) if isinstance(v, dict) else k}
                        for k, v in list(communities_data.items())[:5]
                    ]

        return {
            "success": True,
            "commune_id": commune_id,
            "commune_name": commune_id.replace('_', ' '),
            "query": query,
            "mode": mode,
            "answer": result,
            "provenance": {
                "entities_used": entities,
                "communities_analyzed": communities,
                "source_commune": commune_id
            }
        }

    except Exception as e:
        logger.error(f"Error querying commune {commune_id}: {e}")
        return {
            "success": False,
            "error": str(e),
            "commune_id": commune_id
        }


async def search_entities_in_commune(
    commune_id: str,
    entity_pattern: str,
    limit: int = 20
) -> dict:
    """
    Search for entities matching a pattern in a commune's knowledge graph.

    Args:
        commune_id: The commune identifier
        entity_pattern: Pattern to search for (case-insensitive)
        limit: Maximum number of results

    Returns:
        List of matching entities with descriptions
    """
    commune_path = get_commune_path(commune_id)
    if not commune_path:
        return {
            "success": False,
            "error": f"Commune '{commune_id}' not found"
        }

    try:
        entities_file = commune_path / "vdb_entities.json"
        if not entities_file.exists():
            return {
                "success": False,
                "error": f"No entities file found for commune '{commune_id}'"
            }

        with open(entities_file, 'r') as f:
            entities_data = json.load(f)

        # Extract entities based on data structure
        all_entities = []
        if isinstance(entities_data, dict):
            # nano-vectordb format: {embedding_dim, data, matrix}
            if 'data' in entities_data and isinstance(entities_data['data'], list):
                for entity_info in entities_data['data']:
                    if isinstance(entity_info, dict):
                        all_entities.append({
                            'id': entity_info.get('__id__', ''),
                            'name': entity_info.get('entity_name', entity_info.get('__id__', '')),
                            'type': entity_info.get('entity_type', 'ENTITY'),
                            'description': entity_info.get('description', '')[:200] if entity_info.get('description') else ''
                        })
            elif '__data__' in entities_data:
                for entity_id, entity_info in entities_data['__data__'].items():
                    if isinstance(entity_info, dict):
                        all_entities.append({
                            'id': entity_id,
                            'name': entity_info.get('entity_name', entity_id),
                            'type': entity_info.get('entity_type', 'UNKNOWN'),
                            'description': entity_info.get('description', '')[:200]
                        })

        # Filter by pattern
        pattern_lower = entity_pattern.lower()
        matching = [
            e for e in all_entities
            if pattern_lower in e['name'].lower() or
               pattern_lower in e.get('description', '').lower()
        ][:limit]

        return {
            "success": True,
            "commune_id": commune_id,
            "pattern": entity_pattern,
            "matches": matching,
            "total_matches": len(matching),
            "total_entities": len(all_entities)
        }

    except Exception as e:
        logger.error(f"Error searching entities in {commune_id}: {e}")
        return {
            "success": False,
            "error": str(e)
        }


async def get_commune_communities(commune_id: str, limit: int = 10) -> dict:
    """
    Get community reports for a commune.

    Args:
        commune_id: The commune identifier
        limit: Maximum number of communities to return

    Returns:
        List of community reports with titles and summaries
    """
    commune_path = get_commune_path(commune_id)
    if not commune_path:
        return {
            "success": False,
            "error": f"Commune '{commune_id}' not found"
        }

    try:
        communities_file = commune_path / "kv_store_community_reports.json"
        if not communities_file.exists():
            return {
                "success": False,
                "error": f"No community reports found for commune '{commune_id}'"
            }

        with open(communities_file, 'r') as f:
            communities_data = json.load(f)

        communities = []
        if isinstance(communities_data, dict):
            for comm_id, comm_info in list(communities_data.items())[:limit]:
                if isinstance(comm_info, dict):
                    communities.append({
                        'id': comm_id,
                        'title': comm_info.get('title', comm_id),
                        'summary': comm_info.get('summary', '')[:500],
                        'rating': comm_info.get('rating', 0),
                        'level': comm_info.get('level', 0)
                    })

        return {
            "success": True,
            "commune_id": commune_id,
            "commune_name": commune_id.replace('_', ' '),
            "communities": communities,
            "total_communities": len(communities_data) if isinstance(communities_data, dict) else 0
        }

    except Exception as e:
        logger.error(f"Error getting communities for {commune_id}: {e}")
        return {
            "success": False,
            "error": str(e)
        }


async def get_contribution_sample(commune_id: str, limit: int = 5) -> dict:
    """
    Get sample contributions from a commune.

    Args:
        commune_id: The commune identifier
        limit: Maximum number of contributions to return

    Returns:
        Sample contributions with content preview
    """
    commune_path = get_commune_path(commune_id)
    if not commune_path:
        return {
            "success": False,
            "error": f"Commune '{commune_id}' not found"
        }

    try:
        chunks_file = commune_path / "kv_store_text_chunks.json"
        if not chunks_file.exists():
            return {
                "success": False,
                "error": f"No contributions found for commune '{commune_id}'"
            }

        with open(chunks_file, 'r') as f:
            chunks_data = json.load(f)

        contributions = []
        if isinstance(chunks_data, dict):
            for chunk_id, chunk_info in list(chunks_data.items())[:limit]:
                if isinstance(chunk_info, dict):
                    content = chunk_info.get('content', '')
                    contributions.append({
                        'id': chunk_id,
                        'content_preview': content[:500] + ('...' if len(content) > 500 else ''),
                        'word_count': len(content.split()),
                        'order': chunk_info.get('chunk_order_index', 0)
                    })

        return {
            "success": True,
            "commune_id": commune_id,
            "commune_name": commune_id.replace('_', ' '),
            "contributions": contributions,
            "total_contributions": len(chunks_data) if isinstance(chunks_data, dict) else 0
        }

    except Exception as e:
        logger.error(f"Error getting contributions for {commune_id}: {e}")
        return {
            "success": False,
            "error": str(e)
        }


# Create MCP Server
server = Server("grand-debat-mcp")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available MCP tools for Grand Débat queries"""
    return [
        Tool(
            name="grand_debat_list_communes",
            description="List all available communes with their 'Cahiers de Doléances' data. Returns commune IDs, names, and statistics about entities, communities, and contributions.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="grand_debat_query",
            description="Query a specific commune's 'Cahier de Doléances' using GraphRAG. Use 'local' mode for entity-based answers or 'global' mode for community-based summaries.",
            inputSchema={
                "type": "object",
                "properties": {
                    "commune_id": {
                        "type": "string",
                        "description": "The commune identifier (e.g., 'Andilly', 'Rochefort')"
                    },
                    "query": {
                        "type": "string",
                        "description": "The question to ask about the commune's citizen contributions"
                    },
                    "mode": {
                        "type": "string",
                        "enum": ["local", "global"],
                        "default": "local",
                        "description": "'local' for entity-based queries, 'global' for community-level summaries"
                    }
                },
                "required": ["commune_id", "query"]
            }
        ),
        Tool(
            name="grand_debat_get_commune_info",
            description="Get detailed information about a commune's GraphRAG index, including entity counts, community reports, and contribution statistics.",
            inputSchema={
                "type": "object",
                "properties": {
                    "commune_id": {
                        "type": "string",
                        "description": "The commune identifier"
                    }
                },
                "required": ["commune_id"]
            }
        ),
        Tool(
            name="grand_debat_search_entities",
            description="Search for entities (concepts, actors, themes) matching a pattern in a commune's knowledge graph.",
            inputSchema={
                "type": "object",
                "properties": {
                    "commune_id": {
                        "type": "string",
                        "description": "The commune identifier"
                    },
                    "pattern": {
                        "type": "string",
                        "description": "Search pattern (case-insensitive)"
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "description": "Maximum number of results"
                    }
                },
                "required": ["commune_id", "pattern"]
            }
        ),
        Tool(
            name="grand_debat_get_communities",
            description="Get community reports (thematic clusters) from a commune's knowledge graph. Communities represent groups of related entities and concepts.",
            inputSchema={
                "type": "object",
                "properties": {
                    "commune_id": {
                        "type": "string",
                        "description": "The commune identifier"
                    },
                    "limit": {
                        "type": "integer",
                        "default": 10,
                        "description": "Maximum number of communities"
                    }
                },
                "required": ["commune_id"]
            }
        ),
        Tool(
            name="grand_debat_get_contributions",
            description="Get sample citizen contributions from a commune's 'Cahier de Doléances'. Returns original text excerpts.",
            inputSchema={
                "type": "object",
                "properties": {
                    "commune_id": {
                        "type": "string",
                        "description": "The commune identifier"
                    },
                    "limit": {
                        "type": "integer",
                        "default": 5,
                        "description": "Maximum number of contributions"
                    }
                },
                "required": ["commune_id"]
            }
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> CallToolResult:
    """Handle tool calls"""
    try:
        if name == "grand_debat_list_communes":
            communes = list_available_communes()
            result = {
                "success": True,
                "communes": communes,
                "total": len(communes),
                "data_path": get_commune_data_base_path()
            }

        elif name == "grand_debat_query":
            commune_id = arguments.get("commune_id", "")
            query = arguments.get("query", "")
            mode = arguments.get("mode", "local")

            if not commune_id or not query:
                result = {"success": False, "error": "commune_id and query are required"}
            else:
                result = await query_commune_graphrag(commune_id, query, mode)

        elif name == "grand_debat_get_commune_info":
            commune_id = arguments.get("commune_id", "")
            if not commune_id:
                result = {"success": False, "error": "commune_id is required"}
            else:
                # Get detailed info
                communes = list_available_communes()
                commune_info = next((c for c in communes if c['id'] == commune_id), None)

                if commune_info:
                    # Add community details
                    communities = await get_commune_communities(commune_id, limit=5)
                    if communities.get('success'):
                        commune_info['community_sample'] = communities.get('communities', [])

                    result = {"success": True, "commune": commune_info}
                else:
                    result = {
                        "success": False,
                        "error": f"Commune '{commune_id}' not found",
                        "available_communes": [c['id'] for c in communes[:10]]
                    }

        elif name == "grand_debat_search_entities":
            commune_id = arguments.get("commune_id", "")
            pattern = arguments.get("pattern", "")
            limit = arguments.get("limit", 20)

            if not commune_id or not pattern:
                result = {"success": False, "error": "commune_id and pattern are required"}
            else:
                result = await search_entities_in_commune(commune_id, pattern, limit)

        elif name == "grand_debat_get_communities":
            commune_id = arguments.get("commune_id", "")
            limit = arguments.get("limit", 10)

            if not commune_id:
                result = {"success": False, "error": "commune_id is required"}
            else:
                result = await get_commune_communities(commune_id, limit)

        elif name == "grand_debat_get_contributions":
            commune_id = arguments.get("commune_id", "")
            limit = arguments.get("limit", 5)

            if not commune_id:
                result = {"success": False, "error": "commune_id is required"}
            else:
                result = await get_contribution_sample(commune_id, limit)

        else:
            result = {"success": False, "error": f"Unknown tool: {name}"}

        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(result, indent=2, ensure_ascii=False))]
        )

    except Exception as e:
        logger.error(f"Error in tool {name}: {e}")
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps({
                "success": False,
                "error": str(e)
            }))]
        )


async def main():
    """Run the MCP server"""
    logger.info("Starting Grand Débat National MCP Server...")
    logger.info(f"Data path: {get_commune_data_base_path()}")

    communes = list_available_communes()
    logger.info(f"Found {len(communes)} communes with GraphRAG data")

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
