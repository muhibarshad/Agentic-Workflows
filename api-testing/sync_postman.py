"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Postman Collection Sync Engine
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Generates a complete Postman Collection v2.1 from the live FastAPI
OpenAPI spec, then injects custom scripts, examples, and auth.

Architecture:
    FastAPI (openapi.json)
        │
        ▼
    Generate Fresh Collection (from OpenAPI paths)
        │
        ▼
    Inject Custom JS Scripts (from custom/ folder)
        │
        ▼
    Inject Request Body Examples (from config.yaml)
        │
        ▼
    Inject Collection Auth (Bearer token)
        │
        ▼
    Inject Descriptions (from OpenAPI summary/description)
        │
        ▼
    Save → RAG_Docs_Platform.postman_collection.json

Usage:
    python api-testing/sync_postman.py
    make postman-sync
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests
import yaml

# ── Logging ───────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("postman-sync")

# ── Paths ─────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "config.yaml"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Configuration Loader
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def load_config() -> dict[str, Any]:
    """Load and validate config.yaml."""
    if not CONFIG_PATH.exists():
        logger.error(f"Config not found: {CONFIG_PATH}")
        sys.exit(1)

    with open(CONFIG_PATH) as f:
        config = yaml.safe_load(f)

    required_keys = ["openapi", "output", "collection", "auth", "scripts"]
    for key in required_keys:
        if key not in config:
            logger.error(f"Missing required config key: '{key}'")
            sys.exit(1)

    logger.info(f"✅ Config loaded: {CONFIG_PATH.name}")
    return config


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OpenAPI Fetcher
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def fetch_openapi(url: str) -> dict[str, Any]:
    """Download the live OpenAPI spec from FastAPI."""
    logger.info(f"📥 Fetching OpenAPI spec from {url}")
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
    except requests.ConnectionError:
        logger.error(
            "❌ Cannot connect to FastAPI server.\n"
            "   Make sure it's running: uvicorn app.main:app --reload"
        )
        sys.exit(1)
    except requests.HTTPError as e:
        logger.error(f"❌ HTTP error fetching OpenAPI: {e}")
        sys.exit(1)

    spec = resp.json()
    path_count = sum(len(methods) for methods in spec.get("paths", {}).values())
    logger.info(f"✅ OpenAPI loaded: {path_count} operations")
    return spec


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Script Loader
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def load_js_file(relative_path: str) -> list[str]:
    """
    Load a JavaScript file and return its lines as a list of strings.
    Postman stores scripts as arrays of lines.
    """
    full_path = SCRIPT_DIR / relative_path
    if not full_path.exists():
        logger.warning(f"⚠️  Script not found: {relative_path}")
        return []

    text = full_path.read_text(encoding="utf-8")
    return text.splitlines()


def build_script_event(listen: str, lines: list[str]) -> dict[str, Any]:
    """Build a Postman event object (prerequest or test)."""
    return {
        "listen": listen,
        "script": {
            "type": "text/javascript",
            "exec": lines,
        },
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Schema → Example Generator
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def resolve_ref(spec: dict[str, Any], ref: str) -> dict[str, Any]:
    """Resolve a $ref pointer like '#/components/schemas/Foo'."""
    parts = ref.lstrip("#/").split("/")
    node = spec
    for part in parts:
        node = node.get(part, {})
    return node


def schema_to_example(spec: dict[str, Any], schema: dict[str, Any], seen: set[str] | None = None) -> Any:
    """
    Generate an example value from an OpenAPI schema object.
    Handles $ref, basic types, objects, and arrays with recursion guards.
    """
    if seen is None:
        seen = set()

    if "$ref" in schema:
        ref = schema["$ref"]
        if ref in seen:
            # Stop infinite recursion on circular schemas
            return {}
        seen.add(ref)
        schema = resolve_ref(spec, ref)

    if "example" in schema:
        return schema["example"]

    schema_type = schema.get("type", "object")

    if schema_type == "object":
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))
        example: dict[str, Any] = {}
        for prop_name, prop_schema in properties.items():
            # Include required fields and fields with defaults
            if prop_name in required or "default" in prop_schema:
                example[prop_name] = schema_to_example(spec, prop_schema, seen)
            elif prop_name in required:
                example[prop_name] = schema_to_example(spec, prop_schema, seen)
            else:
                example[prop_name] = schema_to_example(spec, prop_schema, seen)
        return example

    if schema_type == "array":
        items = schema.get("items", {})
        return [schema_to_example(spec, items, seen)]

    # Primitives
    type_defaults: dict[str, Any] = {
        "string": "string",
        "integer": 0,
        "number": 0.0,
        "boolean": True,
    }

    fmt = schema.get("format", "")
    if fmt == "uuid":
        return "{{website_id}}"
    if fmt == "email":
        return "user@example.com"
    if fmt == "date-time":
        return "2024-01-01T00:00:00Z"
    if fmt == "uri":
        return "https://example.com"

    return schema.get("default", type_defaults.get(schema_type, ""))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# URL Builder
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def build_postman_url(path: str, query_params: list[dict] | None = None) -> dict[str, Any]:
    """
    Convert an OpenAPI path like '/api/auth/login' to a Postman URL object.
    Path parameters {foo} become {{foo}} for Postman variables.
    """
    # Replace {param} with {{param}} for Postman
    postman_path = path.replace("{", "{{").replace("}", "}}")

    segments = [s for s in postman_path.split("/") if s]
    raw = "{{base_url}}" + postman_path

    url: dict[str, Any] = {
        "raw": raw,
        "host": ["{{base_url}}"],
        "path": segments,
    }

    if query_params:
        url["query"] = query_params

    return url


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Request Item Builder
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def build_request_item(
    spec: dict[str, Any],
    path: str,
    method: str,
    operation: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    """Build a single Postman request item from an OpenAPI operation."""

    operation_id = operation.get("operationId", "")
    summary = operation.get("summary", operation_id)
    description = operation.get("description", summary)
    scripts_config = config.get("scripts", {}).get(operation_id, {})

    # ── Events (scripts) ──────────────────────────────────────────────
    events: list[dict[str, Any]] = []

    prerequest_file = scripts_config.get("prerequest")
    if prerequest_file:
        lines = load_js_file(prerequest_file)
        if lines:
            events.append(build_script_event("prerequest", lines))

    tests_file = scripts_config.get("tests")
    if tests_file:
        lines = load_js_file(tests_file)
        if lines:
            events.append(build_script_event("test", lines))

    # ── Query Parameters ──────────────────────────────────────────────
    query_params: list[dict[str, Any]] = []
    for param in operation.get("parameters", []):
        if param.get("in") == "query":
            schema = param.get("schema", {})
            query_params.append({
                "key": param["name"],
                "value": str(schema.get("default", "")),
                "description": param.get("description", ""),
            })

    # ── URL ────────────────────────────────────────────────────────────
    url = build_postman_url(path, query_params if query_params else None)

    # ── Request Body ──────────────────────────────────────────────────
    request_obj: dict[str, Any] = {
        "method": method.upper(),
        "header": [],
        "url": url,
        "description": description,
    }

    # Check for custom example in config first, then auto-generate
    request_body = operation.get("requestBody", {})
    json_content = (
        request_body
        .get("content", {})
        .get("application/json", {})
    )

    if json_content:
        request_obj["header"].append({
            "key": "Content-Type",
            "value": "application/json",
        })

        # Prefer config example > schema auto-generation
        custom_example = scripts_config.get("example")
        if custom_example:
            body_str = custom_example.strip()
        else:
            body_schema = json_content.get("schema", {})
            example_data = schema_to_example(spec, body_schema)
            body_str = json.dumps(example_data, indent=2)

        request_obj["body"] = {
            "mode": "raw",
            "raw": body_str,
            "options": {"raw": {"language": "json"}},
        }

    # ── Build final item ──────────────────────────────────────────────
    item: dict[str, Any] = {
        "name": summary or operation_id,
        "request": request_obj,
        "response": [],
    }

    if events:
        item["event"] = events

    return item


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Collection Builder
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def build_collection(
    spec: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    """
    Build a complete Postman Collection v2.1 from an OpenAPI spec.
    Groups requests into folders by tag.
    """
    folder_names = config.get("folder_names", {})

    # ── Group operations by tag ───────────────────────────────────────
    folders: dict[str, list[dict[str, Any]]] = {}

    for path, methods in spec.get("paths", {}).items():
        for method, operation in methods.items():
            if method in ("parameters", "servers", "summary", "description"):
                continue  # skip non-method keys

            tags = operation.get("tags", ["Uncategorized"])
            tag = tags[0] if tags else "Uncategorized"

            item = build_request_item(spec, path, method, operation, config)

            if tag not in folders:
                folders[tag] = []
            folders[tag].append(item)

    # ── Build folder items ────────────────────────────────────────────
    collection_items: list[dict[str, Any]] = []
    for tag, items in folders.items():
        display_name = folder_names.get(tag, tag)
        collection_items.append({
            "name": display_name,
            "description": f"Endpoints tagged: {tag}",
            "item": items,
        })

    # ── Collection-level Auth ─────────────────────────────────────────
    auth_config = config.get("auth", {})
    collection_auth = {
        "type": auth_config.get("type", "bearer"),
        "bearer": [
            {
                "key": "token",
                "value": f"{{{{{auth_config.get('token_variable', 'access_token')}}}}}",
                "type": "string",
            }
        ],
    }

    # ── Collection-level Scripts ──────────────────────────────────────
    collection_events: list[dict[str, Any]] = []
    coll_scripts = config.get("collection_scripts", {})

    prerequest_file = coll_scripts.get("prerequest")
    if prerequest_file:
        lines = load_js_file(prerequest_file)
        if lines:
            collection_events.append(build_script_event("prerequest", lines))

    tests_file = coll_scripts.get("tests")
    if tests_file:
        lines = load_js_file(tests_file)
        if lines:
            collection_events.append(build_script_event("test", lines))

    # ── Assemble Collection ───────────────────────────────────────────
    coll_config = config.get("collection", {})
    collection: dict[str, Any] = {
        "info": {
            "_postman_id": "rag-docs-platform-collection",
            "name": coll_config.get("name", "API Collection"),
            "description": coll_config.get("description", ""),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": collection_auth,
        "variable": [],
        "item": collection_items,
    }

    if collection_events:
        collection["event"] = collection_events

    return collection


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Validator
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def validate_collection(collection: dict[str, Any]) -> bool:
    """Basic structural validation of the generated collection."""
    errors: list[str] = []

    if "info" not in collection:
        errors.append("Missing 'info' block")
    if "item" not in collection:
        errors.append("Missing 'item' (folders)")
    if not collection.get("item"):
        errors.append("Collection has no folders/requests")

    # Count total requests
    total = 0
    for folder in collection.get("item", []):
        total += len(folder.get("item", []))

    if total == 0:
        errors.append("Collection has 0 requests")

    if errors:
        for e in errors:
            logger.error(f"❌ Validation: {e}")
        return False

    logger.info(f"✅ Validation passed: {len(collection['item'])} folders, {total} requests")
    return True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Writer
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def save_collection(collection: dict[str, Any], output_file: str) -> Path:
    """Write the collection JSON to disk."""
    output_path = SCRIPT_DIR / output_file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(collection, f, indent=2, ensure_ascii=False)
        f.write("\n")

    size_kb = output_path.stat().st_size / 1024
    logger.info(f"💾 Saved: {output_path.name} ({size_kb:.1f} KB)")
    return output_path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Main
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def main() -> None:
    """
    Full synchronization pipeline:
    1. Load config
    2. Fetch OpenAPI spec
    3. Build collection
    4. Validate
    5. Save
    """
    logger.info("━" * 60)
    logger.info("  Postman Collection Sync — Starting")
    logger.info("━" * 60)

    # 1. Load config
    config = load_config()

    # 2. Fetch OpenAPI
    openapi_url = config["openapi"]["url"]
    spec = fetch_openapi(openapi_url)

    # 3. Build collection
    collection = build_collection(spec, config)

    # 4. Validate
    if not validate_collection(collection):
        logger.error("❌ Sync aborted — validation failed")
        sys.exit(1)

    # 5. Save
    output_file = config["output"]["collection_file"]
    output_path = save_collection(collection, output_file)

    logger.info("━" * 60)
    logger.info("  ✅ Sync Complete!")
    logger.info(f"  📄 {output_path}")
    logger.info("  🛡️  Environment file: UNTOUCHED")
    logger.info("━" * 60)


if __name__ == "__main__":
    main()
