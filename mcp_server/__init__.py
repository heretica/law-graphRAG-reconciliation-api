"""
Grand Débat National MCP Server Package

This package provides an MCP (Model Context Protocol) server for querying
the Grand Débat National GraphRAG knowledge graphs.
"""

from .grand_debat_mcp import (
    server,
    list_available_communes,
    query_commune_graphrag,
    search_entities_in_commune,
    get_commune_communities,
    get_contribution_sample,
)

__all__ = [
    "server",
    "list_available_communes",
    "query_commune_graphrag",
    "search_entities_in_commune",
    "get_commune_communities",
    "get_contribution_sample",
]
