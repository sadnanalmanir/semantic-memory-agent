# AGSMO ontology (repository mirror)

The **installable** copy of the Agent Semantic Memory Ontology lives at:

```text
src/semantic_memory_agent/ontology/agsmo.ttl
```

That path is what `pip install` / the wheel ships and what
`default_ontology_path()` resolves first.

This directory (`ontology/agsmo.ttl`) is a **mirror for browsing and docs**.
When refreshing from [agsmo](https://github.com/sadnanalmanir/agsmo), update **both**:

```bash
cp /path/to/agsmo/ontology/agsmo.ttl src/semantic_memory_agent/ontology/agsmo.ttl
cp src/semantic_memory_agent/ontology/agsmo.ttl ontology/agsmo.ttl
```

Tests assert the two files are identical.
