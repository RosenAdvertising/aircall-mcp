# Changelog

## 0.2.0

- Added four MCP effect hints to each of the 22 existing tools and published server instructions.
- Added capabilities, workflow and safety references. The existing security notes URI returns the same safety text.
- Updated missed-call and team reports to accept optional local dates, keep a fixed call window and calculate results from returned pages.
- Added list metadata for the number returned, requested limit, continuation and truncation. The deprecated `per_page` alias still overrides `limit`.
- Expected MCP tool errors now start with a stable error code and include a recovery step. Clients parsing the previous message prefix should switch to the codes in the safety reference.

## 0.1.0

- Initial Aircall tools, prompts, resources, credential setup and verification.
