# Developer Guidelines

Clone this repository locally:
<!-- markdownlint-disable MD013 -->
[Instructions](https://github.com/averna-reuse/.github-private/blob/main/profile/getting-started/repo-cloning.md) (requires GitHub access).
<!-- markdownlint-enable MD013 -->

It is recommended to create a virtual environment. If you have the project open
in Visual Studio Code, this can be done easily by opening the command palette
(CTRL-SHIFT-P) and searching for _Python: Create Environment..._. This action is
only available if you have installed the python extension in VSCode.

Finally, the required packages need to be installed in the virtual environment.
Open a terminal in Visual Studio Code and execute `pip install -r
requirements.txt` (VSCode activates the virtual environment automatically).

When you change the library, follow
[`docs/developer/change-validation.md`](change-validation.md) to
run the tests, build local packages, and validate them from downstream
projects.

## How To Generate Help Docs

Render HTML help from the package docstrings:

```bash
PYTHONPATH=src python scripts/generate_help.py
```

The files are written to `build/help`; the CI build publishes them as workflow
artifacts.
