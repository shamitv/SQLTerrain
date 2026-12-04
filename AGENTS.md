# Working on DemoDataWarehouse

Alder House is a synthetic retailer with one warehouse shaped by decades of change. The project will produce a portable dataset for analysts and for teams testing talk-to-data systems. Those teams own their prompts, system runs, and scoring. This repository verifies the warehouse it supplies.

Start with the [warehouse design brief](docs/warehouse-design.md) for the business history and the [implementation roadmap](docs/plans/warehouse-implementation/README.md) for the current phase and its handoff.

## Design discovery cases around evidence

- Keep conventional table names, physical keys, constraints, and descriptions of source systems. Give the analyst enough context to find the relevant records. The work of discovery should come from the way the business recorded an event.
- For each discovery case, record the business question, two plausible readings, their scope, and an observation that would distinguish them. Populate ordinary transactions where both readings agree and multiple transactions where they diverge. Use a separately observed business event, such as a signed receipt or a settled tender, to check the reading.
- Verify the grain in the rows. Profile candidate keys by source and period, inspect one-to-many joins, and compare totals before and after a join. A declared foreign key establishes a relationship. Whether that join duplicates a sale depends on the related rows.
- For a question the data cannot settle, show two concrete explanations consistent with **all** available records. Document what can still be reported, such as a receipt total whose allocation to individual items was lost.
- Keep the 2016 kettle example stable as a tutorial. Maintain a separate pair of reproducible discovery datasets with identical analyst-visible schema and ordinary documentation. Use the same business question for both, and show from the records why a different interpretation is required. Preserve the evidence in both profiles and on both engines.
- Give analysts the database and its ordinary documentation. Keep scenario keys, variant rules, worked solutions, and reconciliation results with the maintainer materials. Review exported files and database metadata, including comments and views, from the analyst’s perspective.

## Keep phase records current

After every work session, update `plan.md`, `to-do.md`, and `status.md` in each phase touched, including a downstream phase whose handoff changed. Record the task ID, change or confirmed assumption, evidence, and next action. Keep implementation items open until their acceptance checks pass. Follow the [roadmap’s update procedure](docs/plans/warehouse-implementation/README.md#after-each-work-session) for partial or blocked work.
