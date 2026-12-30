"""Create or update the repository's starter triage labels using GitHub CLI."""

import os
import subprocess

REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "Gashaw512/OmniMind")
LABELS = (
    ("bug", "d73a4a", "Confirmed or suspected product defect"),
    ("feature", "a2eeef", "Product capability proposal"),
    ("documentation", "0075ca", "Docs improvement"),
    ("connector", "5319e7", "Knowledge source connector"),
    ("good first issue", "7057ff", "Scoped contribution suitable for a new contributor"),
    ("help wanted", "008672", "Maintainer welcomes outside help"),
    ("needs-triage", "ededed", "Needs initial maintainer review"),
    ("security", "b60205", "Security-sensitive work; do not disclose vulnerabilities publicly"),
)


def main() -> None:
    for name, color, description in LABELS:
        subprocess.run(
            [
                "gh",
                "label",
                "create",
                name,
                "--repo",
                REPOSITORY,
                "--color",
                color,
                "--description",
                description,
                "--force",
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
