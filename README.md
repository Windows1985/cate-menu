# Cate dining menu

Browse every logged Cate School dining hall meal, search a dish to see every day it's served, and play with menu stats.

- `index.html` — the app (static, no build step)
- `data.json` — menu data, refreshed daily by `.github/workflows/refresh.yml`
- `scrape.py` — pulls all menus from the FLIK/Nutrislice API into `data.json`

Hosted with GitHub Pages. To refresh manually: Actions tab → "Refresh menu data" → Run workflow.
