# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import re


MAX_RESPONSE_LENGTH = 20000


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _clean_scientific_name(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("Scientific name must be text")

    name = " ".join(value.strip().split())
    if not name or len(name) > 80:
        raise gl.vm.UserError(
            "Enter a scientific name between 1 and 80 characters"
        )

    if re.fullmatch(r"[A-Za-z][A-Za-z0-9 .'-]*", name) is None:
        raise gl.vm.UserError(
            "Use English letters, numbers, spaces, periods, apostrophes, or hyphens"
        )

    return name


def _extract_taxon(payload_text: str, requested_name: str):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    total_results = payload.get("total_results")
    results = payload.get("results")

    if (
        isinstance(total_results, bool)
        or not isinstance(total_results, int)
        or total_results < 0
        or not isinstance(results, list)
    ):
        return None

    requested_normalized = " ".join(requested_name.lower().split())

    for taxon in results[:10]:
        if not isinstance(taxon, dict):
            return None

        scientific_name = taxon.get("name")
        if not isinstance(scientific_name, str) or not scientific_name.strip():
            return None

        normalized_result = " ".join(scientific_name.lower().split())
        if normalized_result != requested_normalized:
            continue

        taxon_id = taxon.get("id")
        rank = taxon.get("rank")
        common_name = taxon.get("preferred_common_name")

        if (
            isinstance(taxon_id, bool)
            or not isinstance(taxon_id, int)
            or taxon_id <= 0
        ):
            return None

        if rank != "species":
            return None

        if common_name is None:
            common_name = ""
        if not isinstance(common_name, str):
            return None

        return {
            "status": "FOUND",
            "requested_name": requested_name,
            "taxon_id": taxon_id,
            "scientific_name": scientific_name.strip(),
            "rank": rank,
            "common_name": common_name.strip(),
        }

    return {
        "status": "NO_MATCH",
        "requested_name": requested_name,
        "results_total": total_results,
    }


class SpeciesCardLedger(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_species(self, scientific_name: str) -> u256:
        scientific_name = _clean_scientific_name(scientific_name)
        encoded_name = scientific_name.replace(" ", "%20")

        source_url = (
            "https://api.inaturalist.org/v1/taxa"
            "?q="
            + encoded_name
            + "&rank=species&per_page=10"
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            taxon = _extract_taxon(response_text, scientific_name)
            if taxon is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            taxon["source_sha256"] = hashlib.sha256(
                response_text.encode("utf-8")
            ).hexdigest()

            return _json(taxon)

        principle = (
            "Independently inspect the returned iNaturalist taxa-search JSON. "
            "Both results must agree on status and requested scientific name. "
            "For FOUND, require exact agreement on taxon ID, scientific name, "
            "rank, and preferred common name. For NO_MATCH, require agreement "
            "on requested name and total results. Ignore response hash differences "
            "only when all required taxonomy fields agree. Do not infer a taxon "
            "or invent a common name."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        taxon_id = None
        canonical_name = ""
        rank = ""
        common_name = ""
        results_total = None
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "NO_MATCH"
                and observed.get("requested_name") == scientific_name
                and isinstance(observed.get("results_total"), int)
                and not isinstance(observed.get("results_total"), bool)
                and observed.get("results_total") >= 0
            ):
                status = "NO_MATCH"
                results_total = observed.get("results_total")
                source_sha256 = observed.get("source_sha256", "")

            elif (
                observed_status == "FOUND"
                and observed.get("requested_name") == scientific_name
                and isinstance(observed.get("taxon_id"), int)
                and not isinstance(observed.get("taxon_id"), bool)
                and observed.get("taxon_id") > 0
                and isinstance(observed.get("scientific_name"), str)
                and isinstance(observed.get("rank"), str)
                and observed.get("rank") == "species"
                and isinstance(observed.get("common_name"), str)
            ):
                status = "RECORDED"
                taxon_id = observed.get("taxon_id")
                canonical_name = observed.get("scientific_name", "")
                rank = observed.get("rank", "")
                common_name = observed.get("common_name", "")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "requested_name": scientific_name,
            "taxon_id": taxon_id,
            "scientific_name": canonical_name,
            "rank": rank,
            "common_name": common_name,
            "results_total": results_total,
            "source_name": "iNaturalist Taxa API",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "iNaturalist is a community-maintained biodiversity platform. "
                "Taxonomy and common names may change or vary by region. This "
                "record is informational and is not an official conservation "
                "assessment or a substitute for expert species identification."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
