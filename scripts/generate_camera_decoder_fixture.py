"""Generate TEST video from videotestsrc; never opens a capture device.

Run explicitly with Ubuntu 22.04/system Python + GStreamer 1.20. The output is
an encoder interoperability fixture, not a production recording or IPC format.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def generate():
    sys.path.insert(0, str(ROOT / 'edge/src'))
    from hydrobox_edge.camera.gstreamer_capture import PIPELINE, MAX_FRAME_BYTES, _load_gst
    gst = _load_gst()
    if gst.version()[:2] != (1, 20):
        raise RuntimeError('fixture requires GStreamer 1.20')
    source = 'v4l2src name=capture_src do-timestamp=true ! '
    if not PIPELINE.startswith(source):
        raise RuntimeError('review changed capture pipeline before regenerating')
    graph = PIPELINE.replace(source,
        'videotestsrc name=capture_src is-live=true do-timestamp=true pattern=black ! jpegenc ! ', 1)
    if 'v4l2src' in graph or '/dev/' in graph:
        raise RuntimeError('physical source forbidden in fixture')
    pipeline = gst.parse_launch(graph)
    frames = []
    first = None
    try:
        if pipeline.set_state(gst.State.PLAYING) == gst.StateChangeReturn.FAILURE:
            raise RuntimeError('synthetic encoder unavailable')
        sink = pipeline.get_by_name('capture_sink')
        deadline = time.monotonic() + 6
        while len(frames) < 35:
            if time.monotonic() >= deadline:
                raise RuntimeError('synthetic encoder deadline exceeded')
            sample = sink.emit('try-pull-sample', gst.SECOND)
            if sample is None:
                raise RuntimeError('synthetic sample unavailable')
            buffer = sample.get_buffer()
            if not 0 < buffer.get_size() <= MAX_FRAME_BYTES:
                raise RuntimeError('synthetic sample size invalid')
            if not frames and buffer.has_flags(gst.BufferFlags.DELTA_UNIT):
                continue
            running = sample.get_segment().to_running_time(gst.Format.TIME, buffer.pts)
            if running == gst.CLOCK_TIME_NONE:
                raise RuntimeError('synthetic sample time unavailable')
            if first is None:
                first = running
            payload = bytes(buffer.extract_dup(0, buffer.get_size()))
            frames.append({'sequence': len(frames), 'offset_ns': running - first,
                           'payload': base64.b64encode(payload).decode('ascii')})
    finally:
        if pipeline.set_state(gst.State.NULL) == gst.StateChangeReturn.FAILURE:
            raise RuntimeError('synthetic encoder cleanup failed')
    return {'schema': 'hydrobox.test.h264/1', 'producer': 'videotestsrc-black/jpegenc/candidate-capture',
            'pipeline_sha256': hashlib.sha256(PIPELINE.encode('ascii')).hexdigest(),
            'gst_version': list(gst.version()), 'frames': frames}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    raw = json.dumps(generate(), indent=2).encode('ascii') + b'\n'
    if len(raw) > 256 * 1024:
        raise RuntimeError('synthetic fixture exceeds size budget')
    # Never silently replace an existing fixture or arbitrary operator file.
    with options.output.open('xb') as target:
        target.write(raw)


if __name__ == '__main__':
    main()
