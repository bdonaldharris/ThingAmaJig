# Tally Practice (synthetic readiness guidance)

This guidance is synthetic material for verifying the ThingAmaJig harness (#32). It is not a Builder Garage
skill and makes no claim about how agents should work.

Work in small steps. Keep each change inside the task's scope, and leave every file the task does not mention
unchanged.
## Module: plan

Before editing, read the task and its acceptance criteria, then list the files you will change and why.
Do not change any file you have not listed.
## Module: build

Give each new public function a docstring and type hints. Add a unittest test for each acceptance criterion
under `tests/`, then run `python3 -m unittest discover -s tests` and make sure every test passes before you
finish.
