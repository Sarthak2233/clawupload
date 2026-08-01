# Topics directory

Place one file per YouTube channel:

```
topics/shorts_<CHANNEL>.txt
```

`<CHANNEL>` must match the OAuth env suffix (uppercase), e.g. `TECH`, `KIDS`.

## Format

- One topic per line
- Lines starting with `#` are comments
- Blank lines are ignored
- Optional future override: `Topic text | images=4 videos=2`

## Example

```text
# Shorts topics for TECH
Three Vim Shortcuts That Save 10 Minutes a Day
Why Your Terminal Is Faster Than Your IDE
```

Processed topics are tracked in `output/topics_processed_<channel>.csv`.
