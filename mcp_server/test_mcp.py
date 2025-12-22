#!/usr/bin/env python3
"""
Test script for Grand Débat MCP Server

Tests all MCP tools including the GraphRAG query functionality.
"""

import asyncio
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp_server.grand_debat_mcp import (
    list_available_communes,
    query_commune_graphrag,
    search_entities_in_commune,
    get_commune_communities,
    get_contribution_sample,
)


async def test_list_communes():
    """Test listing available communes"""
    print("\n" + "=" * 60)
    print("TEST 1: List Communes")
    print("=" * 60)

    communes = list_available_communes()
    print(f"Found {len(communes)} communes")

    for c in communes[:5]:
        print(f"  - {c['id']}: {c['entity_count']} entities, {c['community_count']} communities")

    if len(communes) > 5:
        print(f"  ... and {len(communes) - 5} more")

    return len(communes) > 0


async def test_entity_search(commune_id: str):
    """Test entity search"""
    print("\n" + "=" * 60)
    print(f"TEST 2: Search Entities in {commune_id}")
    print("=" * 60)

    result = await search_entities_in_commune(commune_id, "impôt", limit=10)

    if result.get('success'):
        print(f"Found {result['total_matches']} matches for 'impôt'")
        for entity in result['matches'][:5]:
            print(f"  - {entity['name']} ({entity['type']})")
        return True
    else:
        print(f"Error: {result.get('error')}")
        return False


async def test_communities(commune_id: str):
    """Test community retrieval"""
    print("\n" + "=" * 60)
    print(f"TEST 3: Get Communities for {commune_id}")
    print("=" * 60)

    result = await get_commune_communities(commune_id, limit=5)

    if result.get('success'):
        print(f"Total communities: {result['total_communities']}")
        for comm in result['communities'][:3]:
            title = comm.get('title', 'N/A')[:50]
            print(f"  - [{comm['id']}] {title}...")
        return True
    else:
        print(f"Error: {result.get('error')}")
        return False


async def test_contributions(commune_id: str):
    """Test contribution retrieval"""
    print("\n" + "=" * 60)
    print(f"TEST 4: Get Contributions from {commune_id}")
    print("=" * 60)

    result = await get_contribution_sample(commune_id, limit=3)

    if result.get('success'):
        print(f"Total contributions: {result['total_contributions']}")
        for contrib in result['contributions'][:2]:
            preview = contrib['content_preview'][:100].replace('\n', ' ')
            print(f"  - [{contrib['id']}] {preview}...")
        return True
    else:
        print(f"Error: {result.get('error')}")
        return False


async def test_graphrag_query(commune_id: str):
    """Test GraphRAG query - THE MAIN TEST"""
    print("\n" + "=" * 60)
    print(f"TEST 5: GraphRAG Query on {commune_id}")
    print("=" * 60)

    query = "Quelles sont les principales préoccupations fiscales des citoyens?"
    print(f"Query: {query}")
    print(f"Mode: local")
    print("-" * 40)

    result = await query_commune_graphrag(commune_id, query, mode="local")

    if result.get('success'):
        print(f"\nAnswer:")
        answer = result.get('answer', 'N/A')
        # Truncate for display
        if len(answer) > 500:
            print(answer[:500] + "...")
        else:
            print(answer)

        print(f"\n--- Provenance ---")
        prov = result.get('provenance', {})
        print(f"Entities used: {len(prov.get('entities_used', []))}")
        print(f"Communities analyzed: {len(prov.get('communities_analyzed', []))}")

        return True
    else:
        print(f"Error: {result.get('error')}")
        return False


async def main():
    """Run all tests"""
    print("=" * 60)
    print("Grand Débat MCP Server - Test Suite")
    print("=" * 60)

    # Test 1: List communes
    test1_pass = await test_list_communes()

    if not test1_pass:
        print("\nFATAL: No communes found. Cannot continue testing.")
        return

    # Get first commune for testing
    communes = list_available_communes()
    test_commune = communes[0]['id']
    print(f"\nUsing test commune: {test_commune}")

    # Test 2: Entity search
    test2_pass = await test_entity_search(test_commune)

    # Test 3: Communities
    test3_pass = await test_communities(test_commune)

    # Test 4: Contributions
    test4_pass = await test_contributions(test_commune)

    # Test 5: GraphRAG query (requires OpenAI API key)
    import os
    if os.environ.get('OPENAI_API_KEY'):
        test5_pass = await test_graphrag_query(test_commune)
    else:
        print("\n" + "=" * 60)
        print("TEST 5: GraphRAG Query (SKIPPED - No OPENAI_API_KEY)")
        print("=" * 60)
        print("Set OPENAI_API_KEY environment variable to test GraphRAG queries")
        test5_pass = None

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"  Test 1 (List Communes):     {'PASS' if test1_pass else 'FAIL'}")
    print(f"  Test 2 (Entity Search):     {'PASS' if test2_pass else 'FAIL'}")
    print(f"  Test 3 (Communities):       {'PASS' if test3_pass else 'FAIL'}")
    print(f"  Test 4 (Contributions):     {'PASS' if test4_pass else 'FAIL'}")
    print(f"  Test 5 (GraphRAG Query):    {'PASS' if test5_pass else 'SKIP' if test5_pass is None else 'FAIL'}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
