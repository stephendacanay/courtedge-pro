name: Daily NBA Props Update

on:
  schedule:
    # Runs daily at 23:00 UTC = 7:00 AM PHT
    - cron: '0 23 * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  update-props:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install --upgrade pip
          pip install nba_api pandas

      - name: Fetch daily NBA props JSON
        run: python fetch_nba_props.py

      - name: Commit & push updated props_data.json
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          if [ -f props_data.json ]; then
            git add props_data.json
            git diff --staged --quiet || git commit -m "chore: auto-update daily NBA props_data.json"
            git push
          fi