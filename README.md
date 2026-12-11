# Public synthetic native Windows feasibility

Experimental synthetic probe only. No Job Scraper application source, production
trust, accounts, tokens, signing keys, licensing configuration or release tools.

Manual workflow only: native windows-11-arm and windows-2022, Python 3.14.10.
Hash-pinned wheels; native OS/interpreter/browser/bundle PE checks; source and
frozen Qt, Excel/Word, SQLite, Ed25519, Credential Manager and mocked HTTP/browser
fixtures. All runtime browser requests are fulfilled locally or aborted. No live
scans, OAuth calls, real email or licensing server calls.

ARM64 uses official snapshot 1739898 (159.0.8154.0); x64 uses Playwright 1.65.2
Chromium revision 1255 (159.0.8154.6). Patch mismatch on ARM64 is a compatibility
experiment. Passing does not approve browser redistribution or production use.

Only synthetic diagnostic artifacts are uploaded, retained for 7 days. Package
ZIP size/SHA-256 and source/frozen results are in result.json. Browser binaries
are built and measured on the runner but are not uploaded publicly while their
production redistribution review remains pending. No installer or release signing.

Run only after approval using the reviewed full source/workflow commit:

    gh workflow run feasibility.yml --repo Elcan-hamid/job-scraper-arm64-feasibility --ref main -f reviewed_source_commit=<reviewed-sha>

The feasibility repository contains only these synthetic files and independent
Git history. The production application repository, secrets and workflows are
not transferred or referenced. The previous private run was cancelled before
changing this repository to public. Public execution requires the reviewed SHA.
