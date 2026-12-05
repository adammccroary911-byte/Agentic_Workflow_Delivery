# Fan-out rules

The Chief decides once, at Plan, and writes the decision in `plan.md` as `fan_out` and `reason`.

## Fan out (parallel packages) only when all hold

- Independent: no package needs another package's output to build or test. `depends_on` is empty for each parallel package.
- No shared files: each file appears in one package only. The checker enforces this.
- No shared state: no two packages change the same schema, migration, config key, lockfile, or generated file.
- Cheap merge: each package touches its own module or folder, so the merges are conflict-free.
- Right size: each package is one commit an Engineer can finish in its 15-minute limit and a reviewer can read in one sitting, roughly under 300 changed lines.

## Stay single-agent (serial) when any holds

- The goal is one package, or under about 100 changed lines.
- Two packages would edit the same file, lockfile, schema, or CI file.
- A later package needs an earlier one's code to run its tests. Use `depends_on`, and the later Engineer branches from the earlier branch.
- The design is not settled. Run the Architect first, then re-plan.

## Join and check

1. Build each wave in parallel. A wave is every package whose dependencies already have a signed sha.
2. QA and Security check each package sha on its own.
3. At release, merge in dependency order with `git merge --no-ff`, each only when `git rev-parse` equals its signed sha.
4. After the last merge, run the project's check once on the merged HEAD. Record it in `report.md`. If it fails, stop merging and escalate. Do not fix on trunk.
5. One package failing does not block independent packages. A package whose dependency failed is not built.
