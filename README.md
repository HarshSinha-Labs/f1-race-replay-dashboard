# F1 Race Replay Dashboard

A local interactive replay prototype that reconstructs race order and context from timestamped position, interval, lap, and tyre-stint records.

## What the code does

- Collects historical session records through OpenF1 endpoints.
- Aligns asynchronous samples to replay frames and documents freshness limits.
- Builds a standalone HTML replay locally, with playback, driver selection, order, gap, lap, and stint context.

This is an educational reconstruction, not official second-by-second timing or a broadcast replacement.

## Run locally

```powershell
python -m pip install -r requirements.txt
python src\build_replay.py
```

The collector requires network access. Source caches, frame data, and the generated HTML are excluded from this public repository by default. OpenF1 is an unofficial service; review rights to underlying timing and position data before redistributing the replay.

## License and data

MIT applies to original project code and documentation only. Third-party data and the data-embedded replay are excluded; see [license scope](LICENSE_SCOPE.md) and the [publication review](GITHUB_PUBLICATION_REVIEW.md).

## Live interactive dashboard

Open the [interactive dashboard](https://vibe-coder-harsh.github.io/f1-race-replay-dashboard/) in a browser. The dashboard includes a visible **Data credits** link with source notes and usage limits.

