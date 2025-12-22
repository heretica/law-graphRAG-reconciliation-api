# Grand Débat National MCP Server

An MCP (Model Context Protocol) server that exposes GraphRAG capabilities for the **Grand Débat National** "Cahiers de Doléances" dataset.

## Overview

This MCP server enables LLMs to query and analyze citizen contributions from the French Grand Débat National (2019). Each commune's "Cahier de Doléances" is indexed as a separate GraphRAG knowledge graph, allowing:

- **Semantic queries** on citizen opinions, proposals, and grievances
- **Entity extraction** of themes, actors, and concepts
- **Community analysis** of related ideas and concerns
- **Provenance tracking** for transparency and traceability

## Features

### Available Tools

| Tool | Description |
|------|-------------|
| `grand_debat_list_communes` | List all available communes with statistics |
| `grand_debat_query` | Query a commune using GraphRAG (local/global mode) |
| `grand_debat_get_commune_info` | Get detailed information about a commune |
| `grand_debat_search_entities` | Search for entities by pattern |
| `grand_debat_get_communities` | Get community reports (thematic clusters) |
| `grand_debat_get_contributions` | Get sample citizen contributions |

### Query Modes

- **Local Mode**: Entity-based queries that find specific mentions and relationships
- **Global Mode**: Community-based summaries that provide high-level themes

## Installation

### Prerequisites

- Python 3.10+
- GraphRAG data processed (see main project README)
- OpenAI API key for query execution

### Install Dependencies

```bash
cd mcp_server
pip install -r requirements.txt
```

## Usage

### Run the MCP Server

```bash
# From the project root
python -m mcp_server.grand_debat_mcp
```

### Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m mcp_server.grand_debat_mcp
```

### Configure for Dust.tt

Add this server to your Dust.tt MCP configuration:

```json
{
  "mcpServers": {
    "grand-debat": {
      "command": "python",
      "args": ["-m", "mcp_server.grand_debat_mcp"],
      "cwd": "/path/to/law-graphRAG-reconciliation-api",
      "env": {
        "GRAND_DEBAT_DATA_PATH": "/path/to/law_data",
        "OPENAI_API_KEY": "your-api-key"
      }
    }
  }
}
```

## Data Structure

Each commune folder contains:

```
law_data/
├── Andilly/
│   ├── vdb_entities.json           # Entity embeddings
│   ├── kv_store_text_chunks.json   # Original contributions
│   ├── kv_store_community_reports.json  # Community summaries
│   └── graph_chunk_entity_relation.graphml  # Knowledge graph
├── Rochefort/
│   └── ...
└── ...
```

## Example Queries

```python
# List available communes
{"name": "grand_debat_list_communes", "arguments": {}}

# Query a commune
{
  "name": "grand_debat_query",
  "arguments": {
    "commune_id": "Rochefort",
    "query": "Quelles sont les principales préoccupations fiscales des citoyens?",
    "mode": "local"
  }
}

# Search for entities
{
  "name": "grand_debat_search_entities",
  "arguments": {
    "commune_id": "Andilly",
    "pattern": "impôt",
    "limit": 10
  }
}
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GRAND_DEBAT_DATA_PATH` | Path to commune data | `./law_data` |
| `OPENAI_API_KEY` | OpenAI API key for queries | Required |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Dust.tt / LLM Client                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              │ MCP Protocol (stdio)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  Grand Débat MCP Server                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Tools:                                                │  │
│  │  - grand_debat_list_communes                         │  │
│  │  - grand_debat_query                                 │  │
│  │  - grand_debat_get_commune_info                      │  │
│  │  - grand_debat_search_entities                       │  │
│  │  - grand_debat_get_communities                       │  │
│  │  - grand_debat_get_contributions                     │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    nano_graphrag Engine                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │   Entities  │  │ Communities │  │   Text Chunks       │ │
│  │   (VDB)     │  │  (Reports)  │  │ (Contributions)     │ │
│  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Per-Commune GraphRAG Indexes                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Andilly  │  │Rochefort │  │  Marans  │  │   ...    │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## License

This project is part of the law-graphRAG-reconciliation-api project.
