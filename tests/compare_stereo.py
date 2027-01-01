"""Compare the release's bundled source and today's implementation on identical pairs."""
from pathlib import Path
import hashlib
import json
import sys
import cv2
import numpy as np
from PIL import Image

version = sys.argv[1]
if version == "1.5":
    package, = Path("reference").rglob("src/stereofine/processing.py")
    sys.path.insert(0,str(package.resolve().parents[1]))
elif version=="1.6":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from stereofine import APP_VERSION
from stereofine.export import save_pair_outputs
from stereofine.processing import ProcessingOptions, process_source
from stereofine.render import render_final_pair
from stereofine.session import browse_source,save_browsed_state
from stereofine.sources import discover_pair_sources
from stereofine.state import LookState

assert APP_VERSION == version
cv2.setNumThreads(1)
def digest(array):
    return hashlib.sha256(array.tobytes()).hexdigest()

def run(method):
    folder = Path("comparison").resolve()/method
    folder.mkdir(exist_ok=True,parents=True)
    if version=="1.5":
        rng = np.random.default_rng(42)
        image = cv2.GaussianBlur(rng.integers(0,256,(480,720,3),dtype=np.uint8),(3,3),0)
        for _ in range(120):
            x,y = int(rng.integers(14,707)), int(rng.integers(14,467))
            cv2.circle(image,(x,y),int(rng.integers(3,10)),(40,153,242),-1)
        shifted = cv2.warpAffine(image,np.float32([[1,0,8],[0,1,1]]),(720,480),borderMode=cv2.BORDER_REFLECT)
        for suffix,pixels in (("l",image),("r",shifted)):
            assert cv2.imwrite(str(folder/f"scene_{suffix}.png"),pixels)
    source, = discover_pair_sources(folder)
    if version=="1.6":
        # Open the untouched 1.5 project before doing new feature detection.
        assert source.sidecar_path.exists()
        old = browse_source(source)
        assert old.state.look.enabled and old.state.exposure==.5
        assert old.state.alignment.method==method
        print("LEGACY",method,source.sidecar_path.name,old.state.look)
    options = ProcessingOptions(analysis_method=method,restart_alignment=True)
    process_source(source,options)
    view = browse_source(source)
    state = view.state
    assert state.alignment.valid and state.alignment.method==method
    assert state.disparity.valid and state.disparity.total_permille is not None
    state.look = LookState()
    state.exposure = 0.
    def render():
        return [digest(a) for a in render_final_pair(view.loaded_pair,state)[:2]]
    plain=render()
    state.exposure=.5
    corrected=render()
    state.look=LookState(enabled=True,strength=.55).normalize()
    assert state.look.preset_id
    preview=render()
    assert plain!=corrected and corrected!=preview
    state.look.enabled=False
    assert render()==corrected
    state.look.enabled=True
    if state.preference_fields is not None and "look" not in state.preference_fields:
        state.preference_fields.append("look")
    save_browsed_state(view)
    reopened = browse_source(source)
    assert reopened.state.look==state.look and reopened.state.exposure==.5
    left,right,_=render_final_pair(reopened.loaded_pair,reopened.state)
    assert [digest(left),digest(right)]==preview
    dest=Path("exports")/version/method
    if version == "1.5":
        profile = dict(sbs_suffix="_meine_Ansicht")
    else:
        from stereofine.photo_profiles import Photos
        profile = dict(photos=Photos(sbs_suffix="_meine_Ansicht"))
    outputs = save_pair_outputs(left,right,dest,"scene",save_cross=True,**profile)
    assert outputs.sbs_path.name=="scene_meine_Ansicht.jpg"
    result = dict(plain=plain,exposed=corrected,look=preview,deviation=state.disparity.total_permille)
    for path in (outputs.sbs_path,outputs.cross_path,outputs.anaglyph_path):
        with Image.open(path) as output:
            result[path.name]=[list(output.size),output.mode,digest(output)]
    print("PAIR",version,method,json.dumps(result),flush=True)
    return result

result = {method:run(method) for method in ("AKAZE","SIFT")}
if version=="1.5":
    Path("previous.json").write_text(json.dumps(result))
else:
    assert result==json.loads(Path("previous.json").read_text())
    print("Both methods, projects, deviations, rendered views and six exports identical.")
