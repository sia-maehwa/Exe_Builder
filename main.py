from brakion_hunter.app import HunterApp, main
from brakion_hunter.compact_ui import build_compact_ui

# Install the compact layout before main() constructs the application window.
HunterApp._build = build_compact_ui

if __name__ == "__main__":
    main()
