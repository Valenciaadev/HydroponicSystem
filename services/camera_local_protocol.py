"""Development import of the canonical pure local-frame codec.

The Debian builder installs that file directly, like schedule_calculator, so a
packaged Desktop never imports or starts Edge merely to parse a media frame.
"""
from pathlib import Path
from runpy import run_path

__all__ = ['MAX_HEADER', 'MAX_PAYLOAD', 'InvalidLocalFrame', 'decode_header',
           'encode_header', 'header_length', 'validate_payload', 'decode_watch', 'encode_watch']

# Importing camera.__init__ also imports its HTTP adapter. Load only this fixed
# pure source file: development Desktop must not depend on Edge's import path.
_codec = run_path(str(Path(__file__).resolve().parents[1] /
                      'edge/src/hydrobox_edge/camera/local_media_protocol.py'))
globals().update({name: _codec[name] for name in __all__})
del _codec
