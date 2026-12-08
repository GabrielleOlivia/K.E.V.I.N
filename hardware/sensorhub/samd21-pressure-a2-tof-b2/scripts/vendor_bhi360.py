"""Install the shared Bosch SDK, including the full image for kevin_live_sensors."""
from pathlib import Path
import runpy


def main():
    installer = Path(__file__).with_name("vendor_bhi360_four.py")
    runpy.run_path(str(installer), run_name="__main__")


if __name__ == "__main__":
    main()
