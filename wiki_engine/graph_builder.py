"""Knowledge Graph JSON builder for Personal OKF / LLM Wiki."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, List, Tuple

from .store import WikiStore, utc_now_iso
from .taxonomy import DOMAIN_LABELS


def build_graph_json(store: WikiStore) -> Dict[str, Any]:
    """Construct `data/graph.json` with nodes, weighted edges, degree stats, and community clusters."""
    pages = store.list_wiki_pages()
    core_pages = [p for p in pages if p["page_type"] in ("concept", "pattern", "decision")]
    page_map = {p["page_id"]: p for p in core_pages}
    slug_to_id = {p["slug"]: p["page_id"] for p in core_pages}

    edges_dict: Dict[Tuple[str, str], Dict[str, Any]] = {}
    degree_counter: Counter[str] = Counter()

    for r in store.list_wiki_links():
        s = r["source_page_id"]
        t = r["target_page_id"]
        if t not in page_map and t in slug_to_id:
            t = slug_to_id[t]
        if s not in page_map or t not in page_map or s == t:
            continue
        pair = (min(s, t), max(s, t))
        if pair in edges_dict:
            edges_dict[pair]["weight"] = round(
                max(edges_dict[pair]["weight"], float(r["weight"])), 2
            )
        else:
            edges_dict[pair] = {
                "source": s,
                "target": t,
                "relation": r["relation"],
                "weight": round(float(r["weight"]), 2),
            }
            degree_counter[s] += 1
            degree_counter[t] += 1

    communities_map: Dict[str, List[str]] = defaultdict(list)
    nodes: List[Dict[str, Any]] = []
    for p in core_pages:
        domain = p["domain"]
        communities_map[domain].append(p["page_id"])
        nodes.append(
            {
                "id": p["page_id"],
                "type": p["page_type"],
                "slug": p["slug"],
                "title": p["title"],
                "description": p["description"],
                "domain": domain,
                "community": DOMAIN_LABELS.get(domain, domain),
                "confidence": p["confidence"],
                "status": p["status"],
                "managed_by": p.get("managed_by", "auto"),
                "sources_count": p["sources_count"],
                "degree": degree_counter[p["page_id"]],
                "updated_at": p["updated_at"],
                "tags": p["tags"],
            }
        )

    communities = [
        {
            "id": domain,
            "label": DOMAIN_LABELS.get(domain, domain),
            "size": len(member_ids),
            "members": member_ids,
        }
        for domain, member_ids in sorted(
            communities_map.items(), key=lambda kv: (-len(kv[1]), kv[0])
        )
    ]

    return {
        "generated_at": utc_now_iso(),
        "stats": {
            "nodes": len(nodes),
            "edges": len(edges_dict),
            "communities": len(communities),
        },
        "communities": communities,
        "nodes": nodes,
        "edges": list(edges_dict.values()),
    }
