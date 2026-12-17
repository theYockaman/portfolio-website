# vendor

- `theyockaman-ui-0.7.0-a987a0c.tgz` - [`@theyockaman/ui`](https://github.com/theYockaman/ui-kit) 0.7.0, packed
  from ui-kit's `main` at commit `a987a0c`. It isn't published to a registry, so `package.json` installs it from
  this file. The public site's `static/tokens.css` is the same release's design tokens.

## Update it

In a ui-kit checkout, on the commit or release tag you want:

```sh
npm ci && npm run build && npm pack -w @theyockaman/ui
```

Copy the `.tgz` here as `theyockaman-ui-<version>-<commit>.tgz`, delete the old one, point `@theyockaman/ui` in
`package.json` at it and run `npm install`. Copy `packages/ui/dist/tokens.css` to
`packages/portfolio/src/portfolio/features/site/static/tokens.css` too, then update this README.
