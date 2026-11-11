#!/bin/zsh
cd -- "$(dirname -- "$0")"
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
