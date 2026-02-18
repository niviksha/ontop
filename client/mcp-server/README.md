# Ontop MCP Server

An [MCP](https://modelcontextprotocol.io) server that wraps a running **Ontop SPARQL endpoint**, letting any MCP-compatible agent (Claude, etc.) query a virtual knowledge graph with SPARQL.

## Prerequisites

- Python 3.10+
- A running Ontop endpoint (default: `http://localhost:8080/sparql`)

## Installation

```bash
pip install .
```

Or for development:

```bash
pip install -e .
```

## Configuration

| Environment variable  | Default                          | Description                        |
|-----------------------|----------------------------------|------------------------------------|
| `ONTOP_ENDPOINT_URL`  | `http://localhost:8080/sparql`   | Full URL of the Ontop SPARQL endpoint |
| `ONTOP_TIMEOUT`       | `60`                             | HTTP request timeout in seconds    |

## Running

```bash
# stdio transport (default, used by Claude Desktop / claude CLI)
ONTOP_ENDPOINT_URL=http://localhost:8080/sparql ontop-mcp-server

# or directly
python -m ontop_mcp.server
```

## Wiring into Claude Code

Add to your `claude_desktop_config.json` (or `.claude/mcp.json`):

```json
{
  "mcpServers": {
    "ontop": {
      "command": "ontop-mcp-server",
      "env": {
        "ONTOP_ENDPOINT_URL": "http://localhost:8080/sparql"
      }
    }
  }
}
```

## Available Tools

| Tool | Description |
|------|-------------|
| `sparql_query(query)` | Execute any SPARQL SELECT / ASK / CONSTRUCT query |
| `list_classes()` | List all RDF classes with instance counts |
| `list_properties()` | List all RDF properties in use |
| `describe_resource(uri)` | Get all predicate/object pairs for a resource |
| `sample_instances(class_uri, limit)` | Sample instances of a class with their properties |

## Example agent interaction

```
User: What classes are available in this knowledge graph?
→ Agent calls list_classes()

User: Show me 5 people and their names
→ Agent calls sparql_query("SELECT ?p ?name WHERE { ?p a <http://example.org/Person> ; <http://example.org/name> ?name } LIMIT 5")

User: Tell me everything about http://example.org/person/42
→ Agent calls describe_resource("http://example.org/person/42")
```
