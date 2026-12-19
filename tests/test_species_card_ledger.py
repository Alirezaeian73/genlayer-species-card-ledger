import importlib.util
import json
import sys
import types
from pathlib import Path


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_contract_path = (
    Path(__file__).resolve().parents[1]
    / "contracts"
    / "species_card_ledger.py"
)

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _spec = importlib.util.spec_from_file_location(
        "species_card_ledger_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


def _payload():
    return {
        "total_results": 3,
        "results": [
            {
                "id": 41964,
                "name": "Panthera leo",
                "rank": "species",
                "preferred_common_name": "Lion",
            },
            {
                "id": 569099,
                "name": "Panthera spelaea",
                "rank": "species",
                "preferred_common_name": "Steppe Lion",
            },
        ],
    }


def test_clean_name_collapses_spaces():
    assert _contract._clean_scientific_name(
        " Panthera   leo "
    ) == "Panthera leo"


def test_clean_name_rejects_empty_long_and_unsafe_values():
    for value in ("", "a" * 81, "lion&other", "<script>"):
        try:
            _contract._clean_scientific_name(value)
        except _UserError:
            pass
        else:
            raise AssertionError(f"Invalid name was accepted: {value!r}")


def test_extract_taxon_finds_exact_species():
    result = _contract._extract_taxon(
        json.dumps(_payload()),
        "Panthera leo",
    )

    assert result == {
        "status": "FOUND",
        "requested_name": "Panthera leo",
        "taxon_id": 41964,
        "scientific_name": "Panthera leo",
        "rank": "species",
        "common_name": "Lion",
    }


def test_extract_taxon_ignores_similar_name_and_returns_no_match():
    payload = {
        "total_results": 1,
        "results": [
            {
                "id": 569099,
                "name": "Panthera spelaea",
                "rank": "species",
                "preferred_common_name": "Steppe Lion",
            }
        ],
    }

    assert _contract._extract_taxon(
        json.dumps(payload),
        "Panthera leo",
    ) == {
        "status": "NO_MATCH",
        "requested_name": "Panthera leo",
        "results_total": 1,
    }


def test_extract_taxon_reports_empty_search():
    result = _contract._extract_taxon(
        json.dumps({"total_results": 0, "results": []}),
        "Panthera leo",
    )

    assert result["status"] == "NO_MATCH"


def test_extract_taxon_allows_missing_common_name():
    payload = {
        "total_results": 1,
        "results": [
            {
                "id": 41964,
                "name": "Panthera leo",
                "rank": "species",
                "preferred_common_name": None,
            }
        ],
    }

    result = _contract._extract_taxon(
        json.dumps(payload),
        "Panthera leo",
    )

    assert result["common_name"] == ""


def test_extract_taxon_rejects_wrong_rank():
    payload = _payload()
    payload["results"][0]["rank"] = "genus"

    assert _contract._extract_taxon(
        json.dumps(payload),
        "Panthera leo",
    ) is None


def test_extract_taxon_rejects_invalid_taxon_id():
    payload = _payload()
    payload["results"][0]["id"] = "41964"

    assert _contract._extract_taxon(
        json.dumps(payload),
        "Panthera leo",
    ) is None


def test_extract_taxon_rejects_bad_json_and_wrong_shape():
    assert _contract._extract_taxon(
        "{bad json",
        "Panthera leo",
    ) is None

    assert _contract._extract_taxon(
        "[]",
        "Panthera leo",
    ) is None


def test_extract_taxon_rejects_oversized_response():
    assert _contract._extract_taxon(
        "x" * 20001,
        "Panthera leo",
    ) is None
