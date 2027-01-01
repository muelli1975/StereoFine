"""Run a real StereoFine queue using the authenticated Windows EXE's modules."""
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
from packaged_modules import load_shipped


def inputs(folder):
    rng = np.random.default_rng(42)
    for index in (1,2,3):
        image = cv2.GaussianBlur(rng.integers(0,256,(480,720,3),dtype=np.uint8),(3,3),0)
        for _ in range(120):
            x,y = int(rng.integers(14,707)), int(rng.integers(14,467))
            cv2.circle(image,(x,y),int(rng.integers(3,10)),(40,153,242),-1)
        shifted = cv2.warpAffine(image,np.float32([[1,0,8],[0,1,1]]),(720,480),borderMode=cv2.BORDER_REFLECT)
        tags = Image.Exif()
        tags[315] = "Stereo test "+str(index)
        for side,pixels in (("l",image),("r",shifted)):
            path = folder/f"scene{index}_{side}.jpg"
            Image.fromarray(pixels).save(path,quality=98,subsampling=0,exif=tags)
    (folder/"scene2_l.jpg").write_bytes(b"invalid image")


def verify(folder):
    from stereofine import batch, metadata, session, sources, worker
    assert batch.__loader__ is loader and metadata.find_exiftool_path().resolve().is_relative_to(exe.parent)
    inputs(folder)
    original = {p:p.read_bytes() for p in folder.glob("*.jpg")}
    pairs = sources.discover_pair_sources(folder)
    assert [p.base_name for p in pairs]==["scene1","scene2","scene3"]
    out = folder/"results"
    options = batch.BatchRunOptions(output_folder=out,save_cross=True,photos=batch.Photos(sbs_suffix="_test"),analysis_workers=2)
    token = worker.CancellationToken()
    def stop(event):
        if event.stage=="export":
            token.cancel()
    try:
        batch.run_batch(pairs,options,cancellation=token,progress=stop)
    except worker.JobCancelled:
        assert token.cancelled and not list(out.rglob("*.jpg"))
    else:
        raise AssertionError("Batch did not stop before the first image write")
    result = batch.run_batch(pairs,options)
    assert len(result.failed)==1 and result.failed[0][0]==pairs[1], result.failed
    assert result.exported_count==2 and not result.warnings, result.warnings
    assert len(list(out.rglob("*.jpg")))==6
    for item, index in zip(result.items,(1,3)):
        source = item.processed.source
        assert source == pairs[index-1]
        state = session.browse_source(source).state
        assert state.alignment.valid and state.alignment.method=="AKAZE" and state.disparity.valid
        output = item.export
        assert output.sbs_path==out/"sbs"/f"scene{index}_test.jpg"
        assert output.cross_path==out/"cross"/f"scene{index}_cross.jpg"
        assert output.anaglyph_path==out/"anaglyph"/f"scene{index}_anaglyph.jpg"
        sizes = []
        for path in (output.sbs_path,output.cross_path,output.anaglyph_path):
            with Image.open(path) as picture:
                picture.load()
                assert picture.format=="JPEG" and picture.getexif()[315]=="Stereo test "+str(index)
                sizes.append(picture.size)
        print("STEREO OUTPUT",source.base_name,sizes,flush=True)
        # The documented 2160 px limit only downsizes. Each small anaglyph
        # must retain the complete dimensions of one view.
        w,h = sizes[2]
        assert sizes[0]==sizes[1]==(2*w,h) and 0<h<2160
    from stereofine.export import save_pair_outputs
    from stereofine.settings import AppSettings
    from stereofine.photo_profiles import Photos
    import tifffile
    ramp = np.arange(64 * 64 * 3, dtype=np.uint16).reshape(64, 64, 3)
    for dtype in (np.uint8, np.uint16):
        left = ramp.astype(dtype)
        right = left[:, ::-1].copy()
        for key in (None, 'tif', 'tif16'):
            settings = AppSettings.from_dict(dict(tiff_sbs=True, photos=(
                Photos(sbs=key).dump() if key else None)))
            restored = AppSettings.from_dict(settings.to_dict())
            profile = Photos.load(restored.photos)
            output = save_pair_outputs(left, right, folder/"precision", f"{dtype.__name__}_{key}",
                                       photos=profile, output_mode="sbs")
            data = tifffile.imread(output.sbs_path)
            assert data.dtype == (np.uint8 if key == 'tif' else np.uint16)
            if key != 'tif':
                expected = np.concatenate((left, right), axis=1).astype(np.uint16)
                np.testing.assert_array_equal(data, expected * (257 if dtype == np.uint8 else 1))
            print("TIFF PROFILE", dtype.__name__, key, data.dtype, flush=True)
    tall = np.full((2400,160,3),128,dtype=np.uint8)
    large = save_pair_outputs(tall,tall,folder/"limit","tall",output_mode="anaglyph")
    with Image.open(large.anaglyph_path) as image:
        image.load()
        assert image.size==(144,2160),image.size
        print("ANAGLYPH LIMIT",image.size,flush=True)
    assert all(path.read_bytes()==before for path,before in original.items())


if __name__=="__main__":
    assert __debug__ and not os.getenv("GH_TOKEN")
    build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
    assert build["mode"]=="regular" and build["app"]=="StereoFine"
    exe = Path("ui-unpacked",build["executable"]).resolve()
    assert hashlib.sha256(exe.read_bytes()).hexdigest()==build["exe_sha256"]
    cv2.setNumThreads(1)
    sys._MEIPASS = str(exe.parent/"_internal")
    sys.executable = str(exe)
    sys.frozen = True
    loader = load_shipped(exe,("stereofine",))
    with TemporaryDirectory() as temp:
        verify(Path(temp).resolve())
    print("STEREO BATCH OK",build["exe_sha256"])
