"""Opt-in comparison using fixed synthetic requests. Run from backend/."""
import argparse
import asyncio
import json
from pathlib import Path

from core.agent import GenerationUnavailable, generate_names, get_model, make_generator
from schemas.name import NameIn
from services.name_validator import BATCH_SIZE

# Both text baselines receive the same plain JSON instruction.
MODES = {
    "rules": (False, False, False),
    "few_shot": (True, False, False),
    "schema": (True, True, False),
    "repair": (True, True, True),
}


async def evaluate(model, cases):
    for label, (examples, structured, repair) in MODES.items():
        invoke = make_generator(model, examples=examples, structured=structured)
        scores = dict(first_parse=0, last_parse=0, first_full=0, final_full=0)
        errors = 0
        for number, case in enumerate(cases, 1):
            try:
                result = await generate_names(case, invoke=invoke, repair=repair)
            except GenerationUnavailable:
                errors += 1
                print(label, number, "unavailable")
                continue
            scores["first_parse"] += result.parsed[0]
            scores["last_parse"] += not result.interrupted and result.parsed[-1]
            scores["first_full"] += result.counts[0] == BATCH_SIZE
            scores["final_full"] += len(result.names) == BATCH_SIZE
            errors += result.interrupted
            print(label, number, result.parsed, result.counts, result.interrupted)
        rates = {key: f"{n}/{len(cases)} ({n/len(cases):.1%})" for key, n in scores.items()}
        print(label, rates, "upstream_errors", errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="send synthetic cases to DeepSeek")
    args = parser.parse_args()
    data = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf8"))
    cases = [NameIn.model_validate(item) for item in data]
    print(len(cases), "cases,", len(MODES), "modes")
    if args.live:
        asyncio.run(evaluate(get_model(), cases))
    else:
        print("Validated inputs only. Use --live for paid model calls.")
