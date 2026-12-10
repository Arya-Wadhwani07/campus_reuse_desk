# Campus catalog and policy validation

[Campus catalog](../fixtures/campus/v1/campus.json) and [policy documents](../policies/documents-v1.json) share release `campus-v1`. The catalog contains the department directory, stock, pickup windows, travel legs, and structured rules. Each policy section has one evidence ID, document ID, heading, and version. The loader checks that stock belongs to its declared department and site, then derives the pickup address, handoff, required slot, preceding cart stop, and evidence IDs from that directory.

| Department | Implementation |
| --- | --- |
| Facilities | Inventory API for furniture and loading capacity. Athletics Annex requires a cart from Operations Dock and a matching loading slot before the eight-minute handoff. |
| Media Services | Booking portal read adapter for AV equipment and media slots. The app owns booking transactions. |
| Event Logistics | Transport portal for carts, dollies, and timed Operations Dock dispatch slots. |
| Engineering AV | Operator queue for a specific portable display and pickup window. Availability remains pending until the assigned operator responds. |

All four channels return the department, location, source version, status, and relevant offers. The scope comes from the active planning run. Temporary failures produce an explicit unavailable status that can trigger a different-site search. They cannot commit a loan.

The in-process SQLite FTS5 index searches policy titles, section headings, and full text. Each lookup returns at most five exact sections. The workflow allows four searches per planning decision and persists the query and returned evidence IDs. A proposal must cite the current applicable sections. For example, general eligibility alone does not cover the Annex cart rule, and the portable-display substitution rule alone does not cover Engineering's handoff procedure. The validated revision stores the selected sections and computed itinerary.

The validator uses live Firestore state for the same read-only preview, proposal submission, and approval checks. It computes handoff duration, travel between ordered stops, and final travel and setup. A projector needs a screen and compatible cable or adapter path. A portable display substitute requires both requester and policy permission. The checkout checks aggregate resource use and slot capacity across the proposed amendments. A feasible plan that covers more complete events ranks ahead, then fewer missing quantities, then fewer changed pickup claims. The comparison and a late route's actual calculated ready time are available to the next planning step.

The [independent acceptance expectations](../fixtures/campus/v1/expectations.json) drive the [emulator scenarios](../tests/integration/test_campus_checkpoint.py). The existing API exchanges retain their v1 shape. Their citation references are checked against the source sections, and the live HTTP mappings are scheduled with Hermes integration.
