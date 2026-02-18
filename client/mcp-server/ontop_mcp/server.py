"""MCP server that wraps an Ontop SPARQL endpoint.

Configuration via environment variables:
  ONTOP_ENDPOINT_URL  - Full URL to the SPARQL endpoint (default: http://localhost:8080/sparql)
  ONTOP_TIMEOUT       - HTTP timeout in seconds (default: 60)
"""

import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

ENDPOINT_URL = os.environ.get("ONTOP_ENDPOINT_URL", "http://localhost:8080/sparql")
TIMEOUT = float(os.environ.get("ONTOP_TIMEOUT", "60"))

mcp = FastMCP(
    "ontop-sparql",
    instructions=(
        "Tools for querying a virtual knowledge graph (VKG) powered by Ontop. "
        "Ontop maps a relational database to RDF on the fly — you query it with SPARQL "
        "and it executes the equivalent SQL against the underlying database. "
        "Start by exploring the schema with list_classes and list_properties, "
        "then run arbitrary SPARQL with sparql_query."
    ),
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _post_sparql(query: str, accept: str) -> httpx.Response:
    with httpx.Client(timeout=TIMEOUT) as client:
        resp = client.post(
            ENDPOINT_URL,
            data={"query": query},
            headers={"Accept": accept},
        )
    resp.raise_for_status()
    return resp


def _format_select(data: dict[str, Any]) -> str:
    """Format a SPARQL SELECT result set as a Markdown table."""
    variables = data["head"]["vars"]
    bindings = data["results"]["bindings"]

    if not bindings:
        return f"No results. Variables: {', '.join(variables)}"

    # Markdown table
    header = "| " + " | ".join(variables) + " |"
    sep = "| " + " | ".join(["---"] * len(variables)) + " |"
    rows = []
    for binding in bindings:
        cells = []
        for var in variables:
            term = binding.get(var)
            if term is None:
                cells.append("")
            elif term["type"] == "uri":
                cells.append(f"<{term['value']}>")
            elif term["type"] == "literal":
                val = term["value"]
                lang = term.get("xml:lang")
                datatype = term.get("datatype")
                if lang:
                    val = f'"{val}"@{lang}'
                elif datatype:
                    val = f'"{val}"^^<{datatype}>'
                else:
                    val = f'"{val}"'
                cells.append(val)
            else:
                cells.append(term.get("value", ""))
        rows.append("| " + " | ".join(cells) + " |")

    total = len(bindings)
    table = "\n".join([header, sep] + rows)
    return f"{table}\n\n({total} result{'s' if total != 1 else ''})"


def _dispatch_result(resp: httpx.Response) -> str:
    content_type = resp.headers.get("content-type", "")
    if "sparql-results+json" in content_type:
        data = resp.json()
        if "boolean" in data:
            return str(data["boolean"]).lower()   # "true" / "false"
        return _format_select(data)
    # CONSTRUCT / DESCRIBE — return raw Turtle
    return resp.text


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def sparql_query(query: str) -> str:
    """Execute a SPARQL SELECT, ASK, or CONSTRUCT query against the virtual knowledge graph.

    Args:
        query: A valid SPARQL query string.

    Returns:
        SELECT  → Markdown table of bindings.
        ASK     → "true" or "false".
        CONSTRUCT / DESCRIBE → Turtle RDF serialisation.
    """
    accept = "application/sparql-results+json, text/turtle;q=0.9"
    try:
        resp = _post_sparql(query, accept)
        return _dispatch_result(resp)
    except httpx.HTTPStatusError as exc:
        return f"HTTP {exc.response.status_code}: {exc.response.text[:500]}"
    except httpx.RequestError as exc:
        return f"Connection error reaching Ontop endpoint ({ENDPOINT_URL}): {exc}"


@mcp.tool()
def list_classes() -> str:
    """List all RDF classes that have at least one instance in the virtual knowledge graph.

    Returns:
        Markdown table of class URIs, ordered alphabetically.
    """
    query = """
SELECT DISTINCT ?class (COUNT(?instance) AS ?count)
WHERE {
  ?instance a ?class .
}
GROUP BY ?class
ORDER BY ?class
LIMIT 200
"""
    return sparql_query(query)


@mcp.tool()
def list_properties() -> str:
    """List all RDF properties used in the virtual knowledge graph.

    Returns:
        Markdown table of property URIs, ordered alphabetically.
    """
    query = """
SELECT DISTINCT ?property
WHERE {
  ?s ?property ?o .
  FILTER(?property != <http://www.w3.org/1999/02/22-rdf-syntax-ns#type>)
}
ORDER BY ?property
LIMIT 200
"""
    return sparql_query(query)


@mcp.tool()
def describe_resource(uri: str) -> str:
    """Retrieve all triples about a specific resource (like SPARQL DESCRIBE).

    Args:
        uri: The full URI of the resource, e.g. http://example.org/person/42

    Returns:
        Markdown table of predicate/object pairs for the given subject.
    """
    query = f"""
SELECT ?predicate ?object
WHERE {{
  <{uri}> ?predicate ?object .
}}
ORDER BY ?predicate ?object
"""
    return sparql_query(query)


@mcp.tool()
def sample_instances(class_uri: str, limit: int = 10) -> str:
    """Return a sample of instances belonging to a given RDF class.

    Args:
        class_uri: The full URI of the class, e.g. http://example.org/Person
        limit:     Maximum number of instances to return (default 10, max 100).

    Returns:
        Markdown table of instance URIs and their properties.
    """
    limit = min(max(1, limit), 100)
    query = f"""
SELECT ?instance ?predicate ?object
WHERE {{
  ?instance a <{class_uri}> .
  ?instance ?predicate ?object .
}}
ORDER BY ?instance ?predicate
LIMIT {limit * 20}
"""
    return sparql_query(query)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
