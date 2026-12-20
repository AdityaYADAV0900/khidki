# -*- coding: utf-8 -*-
"""Schema validation tests for ParsedResponse v1.0 and gold dataset fixtures."""
import pytest
from khidki_ai.dataset import gold_as_parsed, load_items
from khidki_ai.schema import make_parsed, validate_parsed


def test_all_gold_items_validate():
    items = load_items()
    assert len(items) >= 800
    for item in items:
        parsed = gold_as_parsed(item)
        validate_parsed(parsed)


@pytest.mark.parametrize(
    "mutator",
    [
        lambda o: o.update({"combustion_source": "gas_stove_bad"}),
        lambda o: o.pop("household_id"),
        lambda o: o.update({"confidence": 1.5}),
        lambda o: o.update({"status": "NO_HAZARD_REPORTED"}),
        lambda o: o.update({"extraction_status": "unknown_status"}),
        lambda o: o.update({"flags": ["not_a_valid_flag"]}),
    ],
)
def test_invalid_parsed_rejected(mutator):
    obj = make_parsed("TEST-001")
    mutator(obj)
    with pytest.raises(ValueError):
        validate_parsed(obj)
