# Sharing the pulse board with OpenCollar

Proposal for review, 2026-12-19. No license change, exception, rights grant or board submission is made here.

Fencecraft wants downstream recipients to be able to study, modify and rebuild the board, including when a vendor sells a modified product. Commercial sales can coexist with that goal. Decide whether reciprocity should extend to a custom integrated design or just to the board before sharing a new revision.

## First step with OpenCollar

Keep the [design](../../hardware/stimulus/README.md) here. Ask about the [interface proposal](https://github.com/open-pasture/opencollar/pull/30) before offering any design files. A documentation PR could point to an external revision and describe interoperability. Keep all board source, excerpts, drawings, fabrication files and copied design text out of that PR. Even the new documentation would be a contribution under their terms. A link does not establish compatibility or safety.

Suggested discussion text, unsent:

> Would you be interested in reviewing Fencecraft's experimental pulse board as an independently maintained option for OpenCollar? We could start with a link and a short compatibility checklist covering mechanical fit, power, fault handling and bench evidence. We want downstream users to keep access to the design and any distributed changes. Could we agree in writing that the external board stays under its own terms, with no separate right to relicense it? We haven't validated the board on hardware yet.

[OpenCollar's contribution terms](https://github.com/open-pasture/opencollar/blob/ba9e28f9b58bca6572fdcdb9d35bbf3dea2899c6/CONTRIBUTING.md) keep copyright with the contributor but also grant Cody Menefee a separate perpetual, worldwide, royalty-free right to use, change and relicense contributions. Their standard hardware license is CERN-OHL-W-2.0. Retaining copyright alone would leave the separate grant in place. A unilateral PR disclaimer is insufficient. Before submitting actual board files, obtain a written, mutually accepted exception covering both the file license and the additional grant, including subsequent changes. Otherwise keep the board external.

## Options for a future release

- **Keep today's terms for now.** [Fencecraft](../../README.md#license) declares GPL-3.0-or-later with third-party exceptions. Keep those notices. Do not assume that distribution of a physical board alone triggers the same obligations as distribution of its source files.
- **Prefer [CERN-OHL-S-2.0](https://spdx.org/licenses/CERN-OHL-S-2.0.html) for review** if the goal includes custom hardware integrated into a product. Sections 1, 3 and 4 address complete source, making and conveying products, and available components. For a proposed collar build, classify the custom carrier, modules and required configuration individually. A standard purchased module may qualify as an available component. Do not promise that every connected app or device would be covered.
- **Consider [CERN-OHL-W-2.0](https://spdx.org/licenses/CERN-OHL-W-2.0.html)** if the intended boundary is the board. Sections 1.8 and 4.2 allow qualifying external material connected through a documented interface to remain outside the required source. This may suit independent collar vendors. It does not resolve the additional grant.

Avoid offering the same revision under a second, more permissive path if the stronger obligations are essential. Existing recipients retain their existing permissions subject to their terms. Neither option forces private changes into our repository or requires a PR back to Fencecraft.

## How to make compliance checkable

1. Inventory the editable design, generators, third-party footprints, models, documentation and firmware by path and rights holder. Review prior grants and get any necessary permissions before changing terms. Keep software decisions separate. Have counsel check the intended scope and exception before adoption.
2. For each covered release, tag the exact revision and archive editable sources, build instructions, parts and substitutions, interface information, notices and change history. Verify a clean rebuild against manufacturing outputs. Manufacturing exports alone cannot substitute for editable source.
3. Under the proposed strong license, supply complete source or notify recipients of its location per section 4.1. Include a durable source URL and revision with each shipment. Maintain the location for at least the section 1.9 period of three years and check it periodically. Follow any required notice placement.
4. For a suspected violation, preserve the shipment details, version, notices and source offered. Compare the actual files against the applicable grant, document gaps, request a correction and track the response. Review sections 8.4 and 8.5 (termination, reinstatement and the 30-day notice procedure) and consult the relevant rights holders before escalating. Document compliance before closing the case.
