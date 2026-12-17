"""Task-independent projection of frozen synthetic resource facts.
No network or model calls. Version records are observations, not inferred truth.
"""
import json
from pathlib import Path
from collections import defaultdict

def project(rows):
    groups = defaultdict(list)
    for row in rows:
        if row.get("synthetic") is not True:
            raise ValueError("synthetic facts required")
        groups[(row["resource_id"], row["version"])].append(row)
    result = []
    for (entity, version), facts in sorted(groups.items()):
        ids = [f["fact_id"] for f in facts]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate fact")
        result.append({"synthetic": True, "notice": "离线合成模拟资料",
                       "entity_id": entity, "version": version,
                       "observations": [{k:f[k] for k in ("fact_id","key","value","unit","valid_from","valid_until","published_at")} for f in facts]})
    return result

def main():
    source = Path(__file__).resolve().parents[1] / "v10_taskdata" / "task_facts.json"
    rows = json.loads(source.read_text(encoding="utf-8"))["facts"]
    docs = project(rows)
    assert sum(len(d["observations"]) for d in docs) == len(rows)
    assert project(rows) == docs
    assert all("task_id" not in d for d in docs)
    print(json.dumps({"versions":len(docs),"facts":len(rows),"sample":docs[0]}, ensure_ascii=False))

if __name__ == "__main__":
    main()
