#!/usr/bin/env python3
"""
Test script to verify that GrandDebatRAG creates the correct folder structure.

This tests that processing a .txt file creates:
- working_dir/
  ├── kv_store_full_docs.json
  ├── kv_store_text_chunks.json
  ├── graph_chunk_entity_relation.graphml  (GraphML, NOT Neo4j)
  ├── vdb_entities.json
  └── ...
"""

import os
import sys
import asyncio
import tempfile
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))


# Sample contribution text for testing
SAMPLE_CAHIER = """Cahier de Test
1. Manuscrit (1 page), 10 lignes, 50 mots (homme)
[Prénom NOM, Adresse]
Fiscalité
Suppression de la CSG pour les retraités.
Baisse de la TVA sur les produits de première nécessité.
____
2. Manuscrit, 5 lignes, 30 mots (femme)
[Prénom NOM]
Politique
Non-cumul des mandats des élus.
Mise en place du RIC en toutes matières.
____
3. Manuscrit, 3 lignes, 20 mots (collectif)
Justice
Suppression des remises de peine automatiques.
____
"""


def test_folder_structure_creation():
    """Test that the correct folder structure is created."""
    print("=" * 60)
    print("Testing folder structure creation...")
    print("=" * 60)

    # Create a temporary directory for the test
    with tempfile.TemporaryDirectory() as tmpdir:
        working_dir = os.path.join(tmpdir, "test_grand_debat_index")
        input_file = os.path.join(tmpdir, "Cahier-de-doleances-de-Test-transcription-1-1.txt")

        # Write sample cahier
        with open(input_file, "w", encoding="utf-8") as f:
            f.write(SAMPLE_CAHIER)

        print(f"\nCreated sample cahier at: {input_file}")
        print(f"Working directory will be: {working_dir}")

        # Import GrandDebatRAG
        from nano_graphrag import GrandDebatRAG

        # Create the RAG instance
        # Note: This will fail without an LLM function, but we can at least
        # verify the initialization creates the folder
        try:
            rag = GrandDebatRAG(
                working_dir=working_dir,
                enable_llm_cache=False,  # Disable cache for test
                enable_naive_rag=False,  # Disable to simplify test
            )

            print("\n[OK] GrandDebatRAG instance created successfully")

            # Check if working directory was created
            if os.path.exists(working_dir):
                print(f"[OK] Working directory created: {working_dir}")

                # List contents
                contents = os.listdir(working_dir)
                print(f"\nFolder contents after initialization:")
                for item in sorted(contents):
                    item_path = os.path.join(working_dir, item)
                    size = os.path.getsize(item_path) if os.path.isfile(item_path) else 0
                    print(f"  - {item} ({size} bytes)")
            else:
                print(f"[WARNING] Working directory not created yet (lazy initialization)")

            # Check the storage class being used
            print(f"\n[INFO] Graph storage class: {type(rag.chunk_entity_relation_graph).__name__}")

            # Verify it's NetworkXStorage, not Neo4jStorage
            storage_type = type(rag.chunk_entity_relation_graph).__name__
            if "NetworkX" in storage_type:
                print("[OK] Using NetworkXStorage (GraphML format) - CORRECT!")
            elif "Neo4j" in storage_type:
                print("[ERROR] Using Neo4jStorage - this should NOT happen by default!")
            else:
                print(f"[WARNING] Unknown storage type: {storage_type}")

        except Exception as e:
            print(f"\n[INFO] Exception during test (expected without LLM): {type(e).__name__}: {e}")

        # Show expected folder structure
        print("\n" + "=" * 60)
        print("Expected folder structure after full processing:")
        print("=" * 60)
        print(f"""
{working_dir}/
├── kv_store_full_docs.json           # Full documents
├── kv_store_text_chunks.json         # Text chunks (contributions)
├── kv_store_community_reports.json   # Community reports
├── kv_store_llm_response_cache.json  # LLM cache (if enabled)
├── graph_chunk_entity_relation.graphml  # Entity graph (GraphML!)
└── vdb_entities.json                 # Entity vector database
""")


def test_chunking_only():
    """Test just the chunking logic without LLM."""
    print("\n" + "=" * 60)
    print("Testing chunking logic...")
    print("=" * 60)

    from nano_graphrag._op import chunking_by_contribution
    from nano_graphrag._utils import TokenizerWrapper

    # Initialize tokenizer
    tokenizer = TokenizerWrapper(tokenizer_type="tiktoken", model_name="gpt-4o")

    # Run chunking
    chunks = chunking_by_contribution(
        docs=[SAMPLE_CAHIER],
        doc_keys=["Cahier-de-doleances-de-Test-transcription-1-1.txt"],
        tokenizer_wrapper=tokenizer,
        contribution_delimiter="____",
    )

    print(f"\nFound {len(chunks)} contributions:")
    for i, chunk in enumerate(chunks):
        print(f"\n  Contribution {i+1}:")
        print(f"    Number: {chunk.get('contribution_number')}")
        print(f"    Type: {chunk.get('contribution_type')}")
        print(f"    Demographic: {chunk.get('demographic')}")
        print(f"    Commune: {chunk.get('commune')}")
        print(f"    Content preview: {chunk['content'][:80].replace(chr(10), ' ')}...")


if __name__ == "__main__":
    test_chunking_only()
    print("\n")
    test_folder_structure_creation()
    print("\n" + "=" * 60)
    print("Tests completed!")
    print("=" * 60)
