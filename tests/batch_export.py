"""Exercise real packaged stereo exports on disposable data, including interruption."""
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from packaged_modules import load_shipped


def inspect(target, dpi=None):
    with Image.open(target) as photo:
        photo.load()
        assert photo.format == "JPEG"
        tags = photo.getexif()
        assert tags[315] == "Package test", tags
        details = tags.get_ifd(34665)
        assert (details[40962], details[40963]) == photo.size
        if dpi:
            assert tags[282] == tags[283] == dpi and tags[296] == 2
        result = hashlib.sha256(photo.convert("RGB").tobytes()).hexdigest()
        print("BATCH PHOTO", target.name, photo.size, dpi, result, flush=True)
        return photo.size, result


def anachroma(source, targets):
    from anachroma import export, worker, matrices, resources
    for name in ("exiftool","cielab"):
        assert resources.find_tool(name).resolve().is_relative_to(exe.parent)
    methods = [m for m in matrices.BUILTINS if m.mode=="cielab" or "Cosima" in m.name]
    assert len(methods)>=3 and any(m.mode=="cielab" for m in methods)
    for method in methods:
        size = export.SizeSpec("Benutzerdefiniert","long",240)
        token = Event()
        def stop(event):
            if event[0]=="batch_progress" and event[-1]=="Übernehme Metadaten...":
                token.set()
        # Cancellation during temporary JPEG creation must preserve existing files.
        original = targets[0].read_bytes()
        aborted = worker.run_batch(source,targets,method,size,95,token,stop)
        assert token.is_set() and aborted.cancelled and aborted.processed==0 and not aborted.errors, aborted
        assert targets[0].read_bytes()==original and not targets[1].exists()
        events = []
        result = worker.run_batch(source,targets,method,size,95,Event(),events.append)
        assert not result.cancelled and not result.warnings and result.processed==2, result
        assert len(result.errors)==1 and source[1].name in result.errors[0] and not targets[1].exists()
        assert [e[1] for e in events if e[0]=="batch_file_done"]==[1,2,3]
        left, right = [inspect(targets[i]) for i in (0,2)]
        assert left[0]==right[0]==(240,150) and left[1]!=right[1]
        print("BATCH OK",method.name,flush=True)


def freeda(source, targets):
    from freeda import batch, metadata, models
    assert metadata.find_exiftool_path().resolve().is_relative_to(exe.parent)
    items = batch.discover_files(source)
    assert [i.source for i in items]==source
    for mode,options in (
        ("Web",models.WebRenderOptions(target_long_edge=1280,caption="Test")),
        ("Print",models.PrintRenderOptions(width_mm=150,height_mm=100,dpi=150,caption="Test")),
    ):
        original = targets[0].read_bytes()
        aborted = batch.run_batch(items,targets,options,cancel=Event(),review=True,
                                  choose_crop=lambda *args: ("cancel",None))
        assert aborted.cancelled and not aborted.errors and not aborted.written
        assert targets[0].read_bytes()==original and not targets[1].exists()
        crop = models.Crop(.05,.1,.9,.8)
        seen = []
        applied = []
        def choose(item,image,opts,index,count):
            seen.append((index,count))
            return "apply",crop
        result = batch.run_batch(items,targets,options,cancel=Event(),review=True,reuse=True,
                                 choose_crop=choose,crop_applied=lambda item,c: applied.append(c))
        assert not result.cancelled and not result.warnings and result.completed==3, result
        assert result.written==[targets[0],targets[2]] and not targets[1].exists()
        assert len(result.errors)==1 and source[1].name in result.errors[0],result
        assert seen==[(1,3)] and applied==[crop,crop]
        left, right = [inspect(targets[i],getattr(options,"dpi",None)) for i in (0,2)]
        assert left[0]==right[0] and left[1]!=right[1]
        if mode=="Print":
            assert left[0]==(886,591)
        else:
            assert max(left[0])==1280
        print("BATCH OK",mode,flush=True)


if __name__=="__main__":
    assert __debug__ and not os.getenv("GH_TOKEN")
    build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
    exe = Path("ui-unpacked",build["executable"]).resolve()
    assert build["mode"]=="regular" and hashlib.sha256(exe.read_bytes()).hexdigest()==build["exe_sha256"]
    app = build["app"]
    run = {"AnaChroma":anachroma,"Freeda":freeda}[app]
    sys._MEIPASS = str(exe.parent/"_internal")
    sys.executable = str(exe)
    sys.frozen = True
    loader = load_shipped(exe,(app.lower(),))
    with TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        source = [base/f"{i}.jpg" for i in range(3)]
        targets = [base/"output"/p.name for p in source]
        source[1].write_bytes(b"broken")
        for i in (0,2):
            image = Image.new("RGB",(640,200),"#b64936")
            x = 0 if i else 320
            image.paste("#4685ca",(x,0,x+320,200))
            tags = Image.Exif()
            tags[315] = "Package test"
            image.save(source[i],quality=98,exif=tags)
        unchanged = [p.read_bytes() for p in source]
        targets[0].parent.mkdir()
        targets[0].write_bytes(unchanged[0])
        run(source,targets)
        assert sys.modules[app.lower()].__loader__ is loader
        assert [p.read_bytes() for p in source]==unchanged
        assert set(base.rglob("*"))==set(source+[targets[0].parent,targets[0],targets[2]])
        print("PACKAGE BATCH OK",app,build["exe_sha256"])
