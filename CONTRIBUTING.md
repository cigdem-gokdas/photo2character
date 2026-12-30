# Contributing to photo2character

Trying it and writing down what went wrong is as useful as code.

## Where help is wanted

- [Try it on macOS or Windows](https://github.com/cigdem-gokdas/photo2character/issues/1) · a good first one
- [Add dungarees to the clothes](https://github.com/cigdem-gokdas/photo2character/issues/2)
- [Read a ponytail or a bun from the photo](https://github.com/cigdem-gokdas/photo2character/issues/3)

The current list: [help wanted](https://github.com/cigdem-gokdas/photo2character/issues?q=is%3Aopen+label%3A%22help+wanted%22). Something else is welcome too; for a big change open an issue first.

## Set up and test

```bash
uv sync
uv run ruff check .
uv run pytest -q            # some tests need Blender 4.2 or newer
uv run photo2character build examples/ayla.jpg
```

The same checks run on every pull request.

## Please keep to this

- No photos of real people in the repository or in an issue. The examples are computer-made.
- A change you can see needs a picture of before and after, made from an example.
- Small pull requests, one thing each. Say what you tried and what you saw.
- Written with AI? Fine, if you ran it and can explain it.
