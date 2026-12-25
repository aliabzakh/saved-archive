# My saves

A private, searchable web app for your saved Instagram posts. It runs on your own computer from Instagram's data export: one search bar, categories, statuses, a globe of places, recipes laid out as steps, music, films and books.

This repository holds the code only. The saved posts and the hand-made lists stay on your computer.

## Run

```
python3 build/1_merge_exports.py      # raw/ -> build/out/
python3 build/2_build_app_data.py     # build/out/ + source/ -> app/data/
python3 server.py                     # http://localhost:8123
```

Put each account's export (JSON) in its own folder in `raw/`, such as `raw/main/`: `saved_posts.json`, `saved_collections.json`, `saved_music.json`. The second step also reads these from `source/`. All of them are optional:

| File | Contents |
|---|---|
| `sections.json` | `sections` (collection name to app section), `rename`, `force_section` (by post id), `recipe_types`, `place_sets`, `place_first`, `search_synonyms`, and `picks_section` for a section of your own with hand-picked posts |
| `locations.csv` | `post_id,place,country,lat,lng,precision` (x exact, c town, a area, r region) |
| `stops.csv` | the same columns plus `kind`, one row per stop of a guide or trip |
| `place_kinds.txt` | `place name or post id\|kind` (place, restaurant, hotel, shop) |
| `practical.txt` | `post id\|kind\|next step` (kind: apply, try, buy, home, unclear) |
| `opportunities.txt` | `name\|what it is\|who can apply\|money\|deadline\|website\|post id` |
| `guides/*.txt` | `# title`, `> note`, `## heading`, `- line\|post ids` |
| `recipe_titles.txt` | `post id\|title` |
| `films.txt`, `books.txt`, `caption_songs.txt` | `title\|detail\|post ids` |

Stars, statuses and notes are saved in `marks.db`. "Suggest something" uses the Claude API if you `pip install anthropic` and put `ANTHROPIC_API_KEY` in `.env`; otherwise it matches by keyword.

"Add covers" saves a small picture per post in `app/covers/`, one click at a time.

`python3 build/4_spotify_playlist.py` makes a private Spotify playlist of the saved songs, through your own Spotify developer app.

`python3 build/3_export_obsidian.py` writes one Markdown note per post. `tests/smoke.py` needs Playwright and a running server.

d3 and topojson-client are in `app/lib/`.
