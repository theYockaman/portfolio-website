# cli

`portfolio-cli`: a terminal client that talks to `portfolio-api` over HTTP. It imports nothing from the app layer, so it can
run on another machine.

Every command but `--help` needs a personal API token: sign in to the web UI, open **Account**, and create one
under **API tokens**. It is shown once. Put it in `PORTFOLIO_TOKEN` (`read -s PORTFOLIO_TOKEN; export PORTFOLIO_TOKEN` keeps it
out of your shell history); `PORTFOLIO_URL` picks the server (default `http://127.0.0.1:8099`).

```sh
uv run portfolio-cli health
uv run portfolio-cli notes add "Call back" --body "Tomorrow at 10"
uv run portfolio-cli notes list --search milk --sort title --limit 50
PORTFOLIO_URL=http://127.0.0.1:8097 uv run portfolio-cli health
```

A revoked token, or one whose user was deactivated, gets `401`.
