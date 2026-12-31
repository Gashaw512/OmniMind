# Documentation website

The documentation is built with MkDocs and Material for MkDocs. The site URL is configured for `https://Gashaw512.github.io/OmniMind/`; the repository remains its source of truth.

## Build locally

Use Python 3.12 or later:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-docs.txt
mkdocs serve
```

Open the local URL printed by MkDocs. Before submitting documentation changes, run:

```bash
mkdocs build --strict
```

The strict build fails on broken local links and other MkDocs warnings. Archived assessment and strategy source files under `docs/archive/` are preserved in Git but excluded from the built site.

The selected Material for MkDocs release line has an announced end-of-life date of 5 May 2027. Review the dependency and migration options before that date; see the [upstream changelog](https://squidfunk.github.io/mkdocs-material/changelog/).

## Enable GitHub Pages

The repository workflow builds the site on pull requests and deploys it on pushes to `master` or `docs/project-presentation`. Both branches publish to the same repository URL; deploying the review branch replaces the current site until a later `master` deployment. The repository owner must enable the publishing source once:

1. Open the repository **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. In **Settings → Environments**, check the `github-pages` environment. If deployment branch rules are used, allow both `master` and `docs/project-presentation`.
4. Push a documentation change to `docs/project-presentation` for review, or to `master` for the default branch, then confirm the **Documentation** workflow completes and publishes the site.

Pages availability and the first remote deployment have not been verified from this repository checkout. A successful local MkDocs build does not enable or prove remote publication.

