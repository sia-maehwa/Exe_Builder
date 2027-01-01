from brakion_hunter.app import HunterApp, main
from brakion_hunter.compact_ui import install_compact_ui

# Install the compact layout before main() constructs the application window.
install_compact_ui(HunterApp)

if __name__ == "__main__":
    main()
