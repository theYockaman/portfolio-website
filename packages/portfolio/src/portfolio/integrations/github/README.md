# github

Reads public data from GitHub with the standard library: `rest(path)` for the REST API (no token needed, 60
requests an hour per address) and `graphql(query, variables, token)` for the GraphQL API (a token is required).
Both raise `ConnectionError` with GitHub's message on any failure. The site feature uses it to show a username's
public repositories, pinned repositories and contribution calendar.

## Folder contents

- [__init__.py](__init__.py) - `headers`, `rest`, `graphql`.

Tests never call GitHub: they replace `rest` and `graphql` with fakes.
