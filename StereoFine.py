import sys
from pathlib import Path

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == '--check-inputs':
        from pathlib import Path
        from stereofine.input_checks import check_inputs
        check_inputs(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == '--check-batch-display':
        from pathlib import Path
        from stereofine.batch_display_check import check_batch_display
        report = Path(sys.argv[2])
        try:
            check_batch_display(report)
        except Exception:
            import json
            import traceback
            report.write_text(json.dumps({"ok": False, "error": traceback.format_exc()}), encoding="utf-8")
            sys.exit(1)
    else:
        from stereofine.gui import run
        run()
