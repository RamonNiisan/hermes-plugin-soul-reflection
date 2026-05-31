# Soul Reflection

        A Hermes Agent plugin for proactive reflection, feedback loops, curiosity queues, and safe self-improvement proposals.

        ## What it is

        This is a public, sanitized Hermes Agent plugin extracted from real local-agent workflows. It is intended as a portfolio-quality example of agent tooling: local-first state, explicit tool schemas, safe defaults, and no committed secrets or personal runtime data.

        ## Installation

        Copy this directory into your Hermes plugins directory and restart Hermes:

        ```bash
        cp -R . "$HERMES_HOME/plugins/soul-reflection"
        ```

        Or symlink it during development:

        ```bash
        ln -s "$(pwd)" "$HERMES_HOME/plugins/soul-reflection"
        ```

## Privacy model

Reflection state is stored locally under the Hermes plugin state directory. The plugin is designed to avoid hardcoded personal identity and to propose improvements without applying risky changes automatically.

        ## Safety notes

        - No API keys, tokens, cookies, logs, browser profiles, or local memory databases are committed.
        - Local paths are resolved from environment variables or the user's home directory.
        - Generated state belongs in ignored runtime directories.

        ## Development checks

        ```bash
        python -m compileall .
        python scripts/security_scan.py .
        ```

        ## License

        MIT
