"""Insert the 40 more IA books from dry_ia_more.jsonl (minus more_dups.json), hidden from the default browse:
type_classes is written empty, and the OCR-derived classes are kept in more_ocr_classes.json
to be restored after cleanup.   python3 -I more_insert.py"""
import json, os, importlib.util
from pathlib import Path
S = Path(__file__).parent; IMP = S.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
rows = [json.loads(l) for l in open(S / "dry_ia_more.jsonl")]
dup = set(json.load(open(S / "more_dups.json")))
rows = [r for r in rows if r["id"] not in dup]
(S / "more_ocr_classes.json").write_text(json.dumps({r["id"]: r["type_classes"] for r in rows if r["type_classes"]}))
sink = im.SupabaseSink(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"], 300)
for r in rows:
    sink.add({**r, "type_classes": []})
sink.flush()
print("inserted", sink.written)
