"""Bounded manual live Ollama check; not part of the deterministic test suite."""
import json
import sys
from pathlib import Path
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.config import settings
from app.planning import DeterministicPlanner,OllamaPlanner,PlanningEngine


def main() -> int:
    base=settings.ollama_url.rstrip("/")
    tags=httpx.get(base+"/api/tags",timeout=4)
    tags.raise_for_status()
    names={item.get("name") for item in tags.json().get("models",[])}
    print("Ollama endpoint: reachable")
    print("Configured model:",settings.ollama_model)
    print("Model available:",settings.ollama_model in names)
    if settings.ollama_model not in names:
        print("Available models:",json.dumps(sorted(n for n in names if n)))
        return 2
    engine=PlanningEngine(DeterministicPlanner(),OllamaPlanner(base,settings.ollama_model,timeout=25))
    plan=engine.create_plan(
        "Investigate supplier invoice INV10025 and identify missing dependencies.",
        {"max_iterations":8,"max_tool_calls":16},
    )
    print("Live planning result source:",plan.reasoning_source)
    print("Validated plan (deterministic fallback is expected if Qwen output violates the schema):")
    print(plan.model_dump_json(indent=2))
    return 0


if __name__=="__main__":
    try: raise SystemExit(main())
    except (httpx.HTTPError,ValueError,KeyError) as exc:
        print("Live Ollama validation failed:",type(exc).__name__,str(exc),file=sys.stderr)
        raise SystemExit(1)
