# SpeciesCardLedger

SpeciesCardLedger creates an on-chain species card using taxonomy metadata from the iNaturalist API.

It stores a scientific name, taxon ID, rank, and preferred common name. It does not provide an official species identification or conservation assessment.

## How it works

1. The caller provides a scientific species name.
2. The contract queries iNaturalist for matching species taxa.
3. It selects an exact scientific-name match and compares the taxon ID, name, rank, and common name.
4. The contract stores the result, source URL, and response SHA-256 on-chain.

## Possible results

- `RECORDED`: An exact species-name match was found and stored.
- `NO_MATCH`: No exact match was found among the returned results.
- `SOURCE_UNAVAILABLE`: The API could not be reached.
- `UNCLEAR`: The response could not be reliably interpreted.

## Contract interface

### `record_species(scientific_name)`

Looks up the species and stores a card. The function returns the record ID.

Example input:

    scientific_name: Panthera leo

### `get_record(record_id)`

Returns the stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source

iNaturalist Taxa API:

`https://api.inaturalist.org/v1/taxa?q={scientific_name}&rank=species&per_page=10`

iNaturalist is a community-maintained biodiversity platform. Names and taxonomy may change or vary by region.

## Deployment and live check

- Contract address: [`0xee91F36589BfE2baf0503BFC5F10FfcfA1366aED`](https://explorer-studio.genlayer.com/address/0xee91F36589BfE2baf0503BFC5F10FfcfA1366aED)
- Deployment transaction: [`0x2778db031c1111dee72a256bbf08567bdaeab9952bd30b82da3ca459bb502e9d`](https://explorer-studio.genlayer.com/tx/0x2778db031c1111dee72a256bbf08567bdaeab9952bd30b82da3ca459bb502e9d)
- Live record transaction: [`0x3c3ffeef050b48ce47bf9ff03d2e2ecd7674c678643ff4eee1bb86be01ed9aba`](https://explorer-studio.genlayer.com/tx/0x3c3ffeef050b48ce47bf9ff03d2e2ecd7674c678643ff4eee1bb86be01ed9aba)

The live example recorded `Panthera leo` as taxon ID `41964`, rank `species`, with the preferred common name `Lion`. The record ID is `0`. The source response SHA-256 is `c7495f4168cbb63d2a226c699e29f89e889e73d8d0759c0e2fd387df101411e7`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

This project is an informational taxonomy demo. iNaturalist metadata may be incomplete or revised. The record is not an official conservation assessment and is not a substitute for expert species identification.
