# Agency and initiative data model

The jurisdiction system identifies legal and geographic units. The agency registry identifies organizations. The existing Facility Registry identifies physical locations and retains its current IDs and legal analyses.

California's canonical agency records are in [agencies.json](../california/agencies.json). Each has a durable agency ID, name, agency type, governing jurisdiction, county GEOID where applicable, related facility IDs and an identity source. Agency IDs must not be reassigned when names change. Optional official websites, public-records contacts and general policy links should be sourced before inclusion.

Initiative-specific assessments belong in separate datasets, linked by agency ID rather than duplicating agency identity. The first dataset is [audio-muting-assessments.json](../initiatives/audio-muting-assessments.json). Unknown is distinct from a negative finding. Research status is separate from policy and technical conclusions.

New records must be reconciled against the jurisdiction and facility inventories. Do not create independent police agency records for cities served solely by another agency under contract. Historical reorganizations should preserve earlier IDs and document successors.

The validation script checks canonical jurisdiction and county references, uniqueness, facility references, assessment coverage, permitted classifications and evidence requirements. The initial public tables are maintained alongside the data and will require regeneration or synchronization when the roster expands.
